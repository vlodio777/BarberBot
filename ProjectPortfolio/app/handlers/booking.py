import logging
from datetime import date, time

from aiogram import Router
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.callbacks import (
    ServiceCallback,
    ServiceConfirmCallback,
    DateCallback,
    TimeCallback,
    BookingConfirmCallback,
    AltSlotCallback,
    AltDateCallback,
)
from app.config import SERVICES, Config
from app.keyboards.inline import (
    get_services_keyboard,
    get_service_confirm_keyboard,
    get_dates_keyboard,
    get_times_keyboard,
    get_booking_confirm_keyboard,
    get_conflict_keyboard,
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


@router.callback_query(ServiceCallback.filter(), BookingStates.choosing_service)
async def on_service_selected(
    callback: CallbackQuery, callback_data: ServiceCallback, state: FSMContext
):
    svc = SERVICES[callback_data.index]
    await state.update_data(service_name=svc["name"], service_price=svc["price"])
    await callback.message.edit_text(
        f"Вы выбрали: {svc['name']} — {svc['price']} ₽",
        reply_markup=get_service_confirm_keyboard(),
    )
    await state.set_state(BookingStates.confirming_service)
    await callback.answer()


@router.callback_query(ServiceConfirmCallback.filter(), BookingStates.confirming_service)
async def on_service_confirm(
    callback: CallbackQuery,
    callback_data: ServiceConfirmCallback,
    state: FSMContext,
    session: AsyncSession,
):
    if callback_data.action == "back":
        await state.update_data(booking_date=None, booking_time=None)
        await callback.message.edit_text(
            "Доступные услуги:", reply_markup=get_services_keyboard()
        )
        await state.set_state(BookingStates.choosing_service)
        await callback.answer()
        return

    # action == "continue"
    service = BookingService(session)
    dates = await service.get_available_dates()
    if not dates:
        await callback.message.edit_text(
            "К сожалению, все слоты на ближайшие 7 дней заняты."
        )
        await state.clear()
        await callback.message.answer(
            "Нажмите «Начать» для новой попытки.",
            reply_markup=get_start_keyboard(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        "Выберите дату:", reply_markup=get_dates_keyboard(dates)
    )
    await state.set_state(BookingStates.choosing_date)
    await callback.answer()


@router.callback_query(DateCallback.filter(), BookingStates.choosing_date)
async def on_date_selected(
    callback: CallbackQuery,
    callback_data: DateCallback,
    state: FSMContext,
    session: AsyncSession,
):
    selected_date = date.fromisoformat(callback_data.date)
    await state.update_data(booking_date=callback_data.date)

    service = BookingService(session)
    times = await service.get_available_times(selected_date)
    if not times:
        alt_dates = await service.get_alternative_dates(selected_date)
        if alt_dates:
            await callback.message.edit_text(
                "На эту дату нет свободных слотов. Выберите другую дату:",
                reply_markup=get_alt_dates_keyboard(alt_dates),
            )
        else:
            await callback.message.edit_text(
                "К сожалению, все слоты на ближайшие 7 дней заняты."
            )
            await state.clear()
            await callback.message.answer(
                "Нажмите «Начать» для новой попытки.",
                reply_markup=get_start_keyboard(),
            )
        await callback.answer()
        return

    await callback.message.edit_text(
        "Выберите время:", reply_markup=get_times_keyboard(times)
    )
    await state.set_state(BookingStates.choosing_time)
    await callback.answer()


@router.callback_query(TimeCallback.filter(), BookingStates.choosing_time)
async def on_time_selected(
    callback: CallbackQuery, callback_data: TimeCallback, state: FSMContext
):
    time_str = callback_data.time.replace("-", ":")
    await state.update_data(booking_time=time_str)
    data = await state.get_data()
    d = date.fromisoformat(data["booking_date"])
    t = time.fromisoformat(time_str)
    summary = format_booking_summary(d, t, data["service_name"], data["service_price"])
    await callback.message.edit_text(
        f"Подтвердите запись:\n\n{summary}",
        reply_markup=get_booking_confirm_keyboard(),
    )
    await state.set_state(BookingStates.confirming_booking)
    await callback.answer()


@router.callback_query(BookingConfirmCallback.filter(), BookingStates.confirming_booking)
async def on_booking_confirm(
    callback: CallbackQuery,
    callback_data: BookingConfirmCallback,
    state: FSMContext,
    session: AsyncSession,
    config: Config,
):
    if callback_data.action == "back":
        await state.update_data(booking_time=None)
        service = BookingService(session)
        data = await state.get_data()
        d = date.fromisoformat(data["booking_date"])
        times = await service.get_available_times(d)
        if times:
            await callback.message.edit_text(
                "Выберите время:", reply_markup=get_times_keyboard(times)
            )
            await state.set_state(BookingStates.choosing_date)
        else:
            dates = await service.get_available_dates()
            if dates:
                await callback.message.edit_text(
                    "Выберите дату:", reply_markup=get_dates_keyboard(dates)
                )
            else:
                await callback.message.edit_text(
                    "К сожалению, все слоты на ближайшие 7 дней заняты."
                )
                await state.clear()
                await callback.message.answer(
                    "Нажмите «Начать» для новой попытки.",
                    reply_markup=get_start_keyboard(),
                )
            await state.set_state(BookingStates.choosing_date)
        await callback.answer()
        return

    # action == "continue"
    data = await state.get_data()
    d = date.fromisoformat(data["booking_date"])
    t = time.fromisoformat(data["booking_time"])

    service = BookingService(session)
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)

    # Check for existing active future bookings
    active_bookings = await service.get_active_future_bookings(user.id)
    if active_bookings:
        nearest = active_bookings[0]
        from app.utils.datetime_utils import format_date_with_weekday

        nearest_info = (
            f"{format_date_with_weekday(nearest.booking_date)}, "
            f"{nearest.booking_time.strftime('%H:%M')} — {nearest.service_name}"
        )
        await callback.message.edit_text(
            f"⚠️ У вас уже есть запись:\n{nearest_info}\n\n"
            f"Всего активных записей: {len(active_bookings)}\n\n"
            "Что хотите сделать?",
            reply_markup=get_conflict_keyboard(),
        )
        await state.set_state(BookingStates.conflict_resolution)
        await callback.answer()
        return

    # No conflicts — try to book
    booking = await service.try_book(
        user_id=user.id,
        service_name=data["service_name"],
        service_price=data["service_price"],
        booking_date=d,
        booking_time=t,
    )
    if booking:
        logger.info(f"Booking created: user={user.telegram_id}, date={d}, time={t}")
        summary = format_booking_summary(d, t, data["service_name"], data["service_price"])
        await callback.message.edit_text(f"✅ Запись подтверждена!\n\n{summary}")
        await state.clear()
        await callback.message.answer(
            "Нажмите «Начать» для новой записи.",
            reply_markup=get_start_keyboard(),
        )
        # Notify admins
        try:
            notif = NotificationService(callback.bot, config)
            await notif.notify_new_booking(user, booking)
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
    """Предлагает альтернативные слоты/даты при занятом слоте."""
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


@router.callback_query(AltSlotCallback.filter())
async def on_alt_slot_selected(
    callback: CallbackQuery, callback_data: AltSlotCallback, state: FSMContext
):
    time_str = callback_data.time.replace("-", ":")
    await state.update_data(booking_time=time_str)
    data = await state.get_data()
    d = date.fromisoformat(data["booking_date"])
    t = time.fromisoformat(time_str)
    summary = format_booking_summary(d, t, data["service_name"], data["service_price"])
    await callback.message.edit_text(
        f"Подтвердите запись:\n\n{summary}",
        reply_markup=get_booking_confirm_keyboard(),
    )
    await state.set_state(BookingStates.confirming_booking)
    await callback.answer()


@router.callback_query(AltDateCallback.filter())
async def on_alt_date_selected(
    callback: CallbackQuery,
    callback_data: AltDateCallback,
    state: FSMContext,
    session: AsyncSession,
):
    selected_date = date.fromisoformat(callback_data.date)
    await state.update_data(booking_date=callback_data.date, booking_time=None)

    service = BookingService(session)
    times = await service.get_available_times(selected_date)
    if not times:
        alt_dates = await service.get_alternative_dates(selected_date)
        if alt_dates:
            await callback.message.edit_text(
                "На эту дату нет свободных слотов. Выберите другую дату:",
                reply_markup=get_alt_dates_keyboard(alt_dates),
            )
        else:
            await callback.message.edit_text(
                "К сожалению, все слоты на ближайшие 7 дней заняты."
            )
            await state.clear()
            await callback.message.answer(
                "Нажмите «Начать» для новой попытки.",
                reply_markup=get_start_keyboard(),
            )
        await callback.answer()
        return

    await callback.message.edit_text(
        "Выберите время:", reply_markup=get_times_keyboard(times)
    )
    await state.set_state(BookingStates.choosing_time)
    await callback.answer()
