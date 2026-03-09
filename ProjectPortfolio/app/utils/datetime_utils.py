from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo

from app.config import TIMEZONE, WORK_HOURS, BOOKING_DAYS_AHEAD

MSK_TZ = ZoneInfo(TIMEZONE)

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def now_msk() -> datetime:
    """Текущее время в Europe/Moscow."""
    return datetime.now(MSK_TZ)


def today_msk() -> date:
    """Текущая дата в Europe/Moscow."""
    return now_msk().date()


def get_available_dates(booked_slots_by_date: dict[date, set[int]]) -> list[date]:
    """Возвращает список дат из ближайших 7 дней, на которых есть хотя бы один свободный слот.
    Для сегодняшней даты учитываются только слоты строго после текущего часа."""
    today = today_msk()
    current_hour = now_msk().hour
    result = []
    for i in range(BOOKING_DAYS_AHEAD):
        d = today + timedelta(days=i)
        booked = booked_slots_by_date.get(d, set())
        if d == today:
            available = [h for h in WORK_HOURS if h > current_hour and h not in booked]
        else:
            available = [h for h in WORK_HOURS if h not in booked]
        if available:
            result.append(d)
    return result


def get_available_times(target_date: date, booked_hours: set[int]) -> list[time]:
    """Возвращает доступные слоты для указанной даты.
    Для сегодня — только слоты строго после текущего часа."""
    today = today_msk()
    current_hour = now_msk().hour
    result = []
    for h in WORK_HOURS:
        if h in booked_hours:
            continue
        if target_date == today and h <= current_hour:
            continue
        result.append(time(h, 0))
    return result


def get_alternative_slots(
    target_date: date, occupied_hour: int, booked_hours: set[int]
) -> list[time]:
    """Альтернативные слоты: сначала позже occupied_hour (по возрастанию),
    затем раньше (по убыванию). Для сегодня — только будущие слоты."""
    today = today_msk()
    current_hour = now_msk().hour

    later = []
    earlier = []
    for h in WORK_HOURS:
        if h == occupied_hour or h in booked_hours:
            continue
        if target_date == today and h <= current_hour:
            continue
        if h > occupied_hour:
            later.append(time(h, 0))
        else:
            earlier.append(time(h, 0))
    # later ascending (already sorted), earlier descending
    return later + list(reversed(earlier))


def format_date_with_weekday(d: date) -> str:
    """Формат: DD.MM (Дн), например '25.01 (Сб)'."""
    weekday = WEEKDAYS_RU[d.weekday()]
    return f"{d.strftime('%d.%m')} ({weekday})"


def format_booking_summary(
    d: date, t: time, service_name: str, service_price: int
) -> str:
    """Форматирует сводку записи: дата, день недели, время, услуга, цена."""
    return (
        f"📅 {format_date_with_weekday(d)}, {t.strftime('%H:%M')}\n"
        f"✂️ {service_name} — {service_price} ₽"
    )
