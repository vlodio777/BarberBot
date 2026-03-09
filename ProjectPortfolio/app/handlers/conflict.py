import logging
from datetime import date, time

from aiogram import Router
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.callbacks import ConflictCallback
from app.config import Config
from app.keyboards.inline import (
    get_services_keyboard,
    get_alt_slots_keyboard,
    get_alt_dates_keyboard,
)
from app.keyboards.reply import get_start_keyboard
from app.services.booking_service import BookingService
from app.services.notification_service import NotificationService
from app.repositories.user_repo import UserRepository
from app.states import BookingStates
from app.utils.datetime_utils import format_booking_summary

logger = logging.getLogger(__name__)

router = Router()


@router.callback_query(ConflictCallback.filter(), BookingStates.conflict_resolution)
async def on_conflict_action(
    callback: CallbackQuery,
    callback_data: ConflictCallback,
    state: FSMContext,
    session: AsyncSession,
    config: Config,
):
    if callback_data.action == "back":
        await state.update_data(booking_date=None, booking_time=None)
        await callback.message.edit_text(
            "Доступные услуги:", reply_markup=get_services_keyboard()
        )
        await state.set_state(BookingStates.choosing_service)
        await callback.answer()
        return

    data = await state.get_data()
    d = date.fromisoformat(data["booking_date"])
    t = time.fromisoformat(data["booking_time"])

    service = BookingService(session)
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)

    if callback_data.action == "cancel_existing":
        active_bookings = await service.get_active_future_bookings(user.id)
        booking_ids = [b.id for b in active_bookings]
        booking = await service.cancel_and_rebook(
            user_id=user.id,
            booking_ids=booking_ids,
            service_name=data["service_name"],
            service_price=data["service_price"],
            booking_date=d,
            booking_time=t,
        )
        if booking:
            logger.info(
                f"Rebook: user={user.telegram_id}, cancelled={len(booking_ids)}, new={d} {t}"
            )
            summary = format_booking_summary(
                d, t, data["service_name"], data["service_price"]
            )
            await callback.message.edit_text(
                f"✅ Существующие записи отменены. Новая запись подтверждена!\n\n{summary}"
            )
            await state.clear()
            await callback.message.answer(
                "Нажмите «Начать» для новой записи.",
                reply_markup=get_start_keyboard(),
            )
            try:
                notif = NotificationService(callback.bot, config)
                await notif.notify_replacement(user, active_bookings, booking)
            except Exception as e:
                logger.error(f"Failed to send admin notification: {e}")
        else:
            await _offer_alternatives(callback, state, session, d, t.hour)

    elif callback_data.action == "add_new":
        booking = await service.try_book(
            user_id=user.id,
            service_name=data["service_name"],
            service_price=data["service_price"],
            booking_date=d,
            booking_time=t,
        )
        if booking:
            logger.info(f"Additional booking: user={user.telegram_id}, date={d}, time={t}")
            summary = format_booking_summary(
                d, t, data["service_name"], data["service_price"]
            )
            await callback.message.edit_text(
                f"✅ Дополнительная запись подтверждена!\n\n{summary}"
            )
            await state.clear()
            await callback.message.answer(
                "Нажмите «Начать» для новой записи.",
                reply_markup=get_start_keyboard(),
            )
            try:
                notif = NotificationService(callback.bot, config)
                await notif.notify_additional(user, booking)
            except Exception as e:
                logger.error(f"Failed to send admin notification: {e}")
        else:
            await _offer_alternatives(callback, state, session, d, t.hour)

    await callback.answer()


async def _offer_alternatives(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    target_date: date,
    occupied_hour: int,
):
    service = BookingService(session)
    alt_slots = await service.get_alternative_slots(target_date, occupied_hour)
    if alt_slots:
        await callback.message.edit_text(
            "Этот слот уже занят. Выберите другое время:",
            reply_markup=get_alt_slots_keyboard(alt_slots),
        )
        return

    alt_dates = await service.get_alternative_dates(target_date)
    if alt_dates:
        await callback.message.edit_text(
            "На эту дату нет свободных слотов. Выберите другую дату:",
            reply_markup=get_alt_dates_keyboard(alt_dates),
        )
        return

    await callback.message.edit_text(
        "К сожалению, все слоты на ближайшие 7 дней заняты."
    )
    await state.clear()
    await callback.message.answer(
        "Нажмите «Начать» для новой попытки.",
        reply_markup=get_start_keyboard(),
    )
