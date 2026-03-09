from datetime import date, time

from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.callbacks import (
    ServiceCallback,
    ServiceConfirmCallback,
    DateCallback,
    TimeCallback,
    BookingConfirmCallback,
    ConflictCallback,
    AltSlotCallback,
    AltDateCallback,
)
from app.config import SERVICES
from app.utils.datetime_utils import format_date_with_weekday


def get_services_keyboard():
    builder = InlineKeyboardBuilder()
    for i, svc in enumerate(SERVICES):
        builder.button(
            text=f"{svc['name']} — {svc['price']} ₽",
            callback_data=ServiceCallback(index=i),
        )
    builder.adjust(1)
    return builder.as_markup()


def get_service_confirm_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Продолжить", callback_data=ServiceConfirmCallback(action="continue"))
    builder.button(text="Назад", callback_data=ServiceConfirmCallback(action="back"))
    builder.adjust(1)
    return builder.as_markup()


def get_dates_keyboard(available_dates: list[date]):
    builder = InlineKeyboardBuilder()
    for d in available_dates:
        builder.button(
            text=format_date_with_weekday(d),
            callback_data=DateCallback(date=d.isoformat()),
        )
    builder.adjust(2)
    return builder.as_markup()


def get_times_keyboard(available_times: list[time]):
    builder = InlineKeyboardBuilder()
    for t in available_times:
        builder.button(
            text=t.strftime("%H:%M"),
            callback_data=TimeCallback(time=t.strftime("%H-%M")),
        )
    builder.adjust(3)
    return builder.as_markup()


def get_booking_confirm_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Подтвердить", callback_data=BookingConfirmCallback(action="continue"))
    builder.button(text="Назад", callback_data=BookingConfirmCallback(action="back"))
    builder.adjust(1)
    return builder.as_markup()


def get_conflict_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Отменить существующие", callback_data=ConflictCallback(action="cancel_existing"))
    builder.button(text="Добавить новую", callback_data=ConflictCallback(action="add_new"))
    builder.button(text="Назад", callback_data=ConflictCallback(action="back"))
    builder.adjust(1)
    return builder.as_markup()


def get_alt_slots_keyboard(slots: list[time]):
    builder = InlineKeyboardBuilder()
    for t in slots:
        builder.button(
            text=t.strftime("%H:%M"),
            callback_data=AltSlotCallback(time=t.strftime("%H-%M")),
        )
    builder.adjust(3)
    return builder.as_markup()


def get_alt_dates_keyboard(dates: list[date]):
    builder = InlineKeyboardBuilder()
    for d in dates:
        builder.button(
            text=format_date_with_weekday(d),
            callback_data=AltDateCallback(date=d.isoformat()),
        )
    builder.adjust(2)
    return builder.as_markup()
