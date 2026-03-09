from aiogram.filters.callback_data import CallbackData


class ServiceCallback(CallbackData, prefix="svc"):
    index: int


class ServiceConfirmCallback(CallbackData, prefix="svc_conf"):
    action: str  # "continue" | "back"


class DateCallback(CallbackData, prefix="date"):
    date: str  # "YYYY-MM-DD"


class TimeCallback(CallbackData, prefix="time"):
    time: str  # "HH-MM" (dash separator to avoid conflict with CallbackData separator)


class BookingConfirmCallback(CallbackData, prefix="book_conf"):
    action: str  # "continue" | "back"


class ConflictCallback(CallbackData, prefix="conflict"):
    action: str  # "cancel_existing" | "add_new" | "back"


class AltSlotCallback(CallbackData, prefix="alt_slot"):
    time: str  # "HH-MM" (dash separator to avoid conflict with CallbackData separator)


class AltDateCallback(CallbackData, prefix="alt_date"):
    date: str  # "YYYY-MM-DD"
