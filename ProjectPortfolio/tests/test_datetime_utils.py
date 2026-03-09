"""Unit tests for app/utils/datetime_utils.py"""

from datetime import date, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from app.utils.datetime_utils import (
    MSK_TZ,
    WEEKDAYS_RU,
    format_booking_summary,
    format_date_with_weekday,
    get_alternative_slots,
    get_available_dates,
    get_available_times,
    now_msk,
    today_msk,
)


# ---------------------------------------------------------------------------
# MSK_TZ and constants
# ---------------------------------------------------------------------------

def test_msk_tz_is_europe_moscow():
    assert MSK_TZ == ZoneInfo("Europe/Moscow")


def test_weekdays_ru_length_and_content():
    assert len(WEEKDAYS_RU) == 7
    assert WEEKDAYS_RU[0] == "Пн"
    assert WEEKDAYS_RU[6] == "Вс"


# ---------------------------------------------------------------------------
# now_msk / today_msk
# ---------------------------------------------------------------------------

def test_now_msk_has_timezone():
    result = now_msk()
    assert result.tzinfo is not None


def test_today_msk_returns_date():
    result = today_msk()
    assert isinstance(result, date)


# ---------------------------------------------------------------------------
# Helpers for mocking "now"
# ---------------------------------------------------------------------------

def _mock_now(year, month, day, hour, minute=0):
    """Return a datetime in MSK for patching now_msk."""
    from datetime import datetime
    return datetime(year, month, day, hour, minute, tzinfo=MSK_TZ)


# ---------------------------------------------------------------------------
# get_available_dates
# ---------------------------------------------------------------------------

class TestGetAvailableDates:
    """Tests for get_available_dates."""

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_all_dates_available_when_nothing_booked(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)  # 08:00 — all slots open

        result = get_available_dates({})
        assert len(result) == 7
        assert result[0] == date(2025, 1, 20)
        assert result[-1] == date(2025, 1, 26)

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_today_excluded_when_all_slots_past(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 20)  # 20:00 — all slots <= 20 past

        result = get_available_dates({})
        assert date(2025, 1, 20) not in result
        assert len(result) == 6

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_date_excluded_when_fully_booked(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)

        fully_booked = {date(2025, 1, 21): set(range(10, 21))}
        result = get_available_dates(fully_booked)
        assert date(2025, 1, 21) not in result

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_today_with_some_future_slots_booked(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 14)  # 14:00

        # Book 15, 16, 17, 18, 19, 20 — no slots left after 14
        booked = {date(2025, 1, 20): {15, 16, 17, 18, 19, 20}}
        result = get_available_dates(booked)
        assert date(2025, 1, 20) not in result


# ---------------------------------------------------------------------------
# get_available_times
# ---------------------------------------------------------------------------

class TestGetAvailableTimes:
    """Tests for get_available_times."""

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_future_date_all_slots_available(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 12)

        result = get_available_times(date(2025, 1, 21), set())
        assert len(result) == 11  # 10..20
        assert result[0] == time(10, 0)
        assert result[-1] == time(20, 0)

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_today_filters_past_and_current_hour(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 14)  # 14:00

        result = get_available_times(date(2025, 1, 20), set())
        # Only hours > 14: 15, 16, 17, 18, 19, 20
        assert len(result) == 6
        assert result[0] == time(15, 0)

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_booked_hours_excluded(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)

        result = get_available_times(date(2025, 1, 21), {10, 12, 14})
        hours = [t.hour for t in result]
        assert 10 not in hours
        assert 12 not in hours
        assert 14 not in hours
        assert 11 in hours

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_empty_when_all_booked(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)

        result = get_available_times(date(2025, 1, 21), set(range(10, 21)))
        assert result == []


# ---------------------------------------------------------------------------
# get_alternative_slots
# ---------------------------------------------------------------------------

class TestGetAlternativeSlots:
    """Tests for get_alternative_slots."""

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_later_first_then_earlier_reversed(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)

        # occupied=14, no booked, future date
        result = get_alternative_slots(date(2025, 1, 21), 14, set())
        hours = [t.hour for t in result]
        # Later: 15, 16, 17, 18, 19, 20 (ascending)
        # Earlier: 13, 12, 11, 10 (descending)
        assert hours == [15, 16, 17, 18, 19, 20, 13, 12, 11, 10]

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_excludes_booked_and_occupied(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 8)

        result = get_alternative_slots(date(2025, 1, 21), 14, {15, 12})
        hours = [t.hour for t in result]
        assert 14 not in hours
        assert 15 not in hours
        assert 12 not in hours

    @patch("app.utils.datetime_utils.now_msk")
    @patch("app.utils.datetime_utils.today_msk")
    def test_today_excludes_past_slots(self, mock_today, mock_now):
        mock_today.return_value = date(2025, 1, 20)
        mock_now.return_value = _mock_now(2025, 1, 20, 14)

        result = get_alternative_slots(date(2025, 1, 20), 16, set())
        hours = [t.hour for t in result]
        # Only hours > 14 and != 16: later=[17,18,19,20], earlier=[15]
        assert hours == [17, 18, 19, 20, 15]


# ---------------------------------------------------------------------------
# format_date_with_weekday
# ---------------------------------------------------------------------------

class TestFormatDateWithWeekday:
    """Tests for format_date_with_weekday."""

    def test_monday(self):
        # 2025-01-20 is Monday
        assert format_date_with_weekday(date(2025, 1, 20)) == "20.01 (Пн)"

    def test_sunday(self):
        # 2025-01-26 is Sunday
        assert format_date_with_weekday(date(2025, 1, 26)) == "26.01 (Вс)"

    def test_saturday(self):
        # 2025-01-25 is Saturday
        assert format_date_with_weekday(date(2025, 1, 25)) == "25.01 (Сб)"


# ---------------------------------------------------------------------------
# format_booking_summary
# ---------------------------------------------------------------------------

class TestFormatBookingSummary:
    """Tests for format_booking_summary."""

    def test_contains_all_required_fields(self):
        result = format_booking_summary(
            date(2025, 1, 20), time(15, 0), "Стрижка", 1500
        )
        assert "20.01" in result
        assert "Пн" in result
        assert "15:00" in result
        assert "Стрижка" in result
        assert "1500" in result
        assert "₽" in result

    def test_format_structure(self):
        result = format_booking_summary(
            date(2025, 1, 25), time(10, 0), "Детская стрижка", 1200
        )
        assert "📅" in result
        assert "✂️" in result
        assert "\n" in result
