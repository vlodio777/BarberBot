import pytest
from datetime import date, time
from unittest.mock import AsyncMock, MagicMock

from app.config import Config
from app.models import User, Booking
from app.services.notification_service import NotificationService


def _make_user(telegram_id=123456, username="testuser", first_name="Иван", last_name="Петров"):
    user = User()
    user.telegram_id = telegram_id
    user.username = username
    user.first_name = first_name
    user.last_name = last_name
    return user


def _make_booking(
    service_name="Стрижка",
    service_price=1500,
    booking_date=date(2025, 1, 25),
    booking_time=time(14, 0),
):
    booking = Booking()
    booking.service_name = service_name
    booking.service_price = service_price
    booking.booking_date = booking_date
    booking.booking_time = booking_time
    return booking


@pytest.fixture
def bot():
    return AsyncMock()


@pytest.fixture
def config():
    return Config(bot_token="test", admin_ids=[111, 222, 333])


@pytest.fixture
def service(bot, config):
    return NotificationService(bot, config)


class TestFormatAdminMessage:
    def test_contains_event_type(self, service):
        user = _make_user()
        booking = _make_booking()
        text = service._format_admin_message("Новая запись", user, booking)
        assert "Новая запись" in text

    def test_contains_username(self, service):
        user = _make_user(username="ivan")
        booking = _make_booking()
        text = service._format_admin_message("Новая запись", user, booking)
        assert "@ivan" in text

    def test_no_username_display(self, service):
        user = _make_user(username=None)
        booking = _make_booking()
        text = service._format_admin_message("Новая запись", user, booking)
        assert "нет username" in text

    def test_contains_telegram_id(self, service):
        user = _make_user(telegram_id=999888)
        booking = _make_booking()
        text = service._format_admin_message("Новая запись", user, booking)
        assert "999888" in text

    def test_contains_service_name_and_price(self, service):
        user = _make_user()
        booking = _make_booking(service_name="Стрижка + борода", service_price=2200)
        text = service._format_admin_message("Новая запись", user, booking)
        assert "Стрижка + борода" in text
        assert "2200" in text

    def test_contains_date_with_weekday(self, service):
        user = _make_user()
        # 2025-01-25 is Saturday (Сб)
        booking = _make_booking(booking_date=date(2025, 1, 25))
        text = service._format_admin_message("Новая запись", user, booking)
        assert "25.01" in text
        assert "Сб" in text

    def test_contains_time(self, service):
        user = _make_user()
        booking = _make_booking(booking_time=time(14, 0))
        text = service._format_admin_message("Новая запись", user, booking)
        assert "14:00" in text

    def test_contains_first_and_last_name(self, service):
        user = _make_user(first_name="Алексей", last_name="Смирнов")
        booking = _make_booking()
        text = service._format_admin_message("Новая запись", user, booking)
        assert "Алексей" in text
        assert "Смирнов" in text


class TestSendToAdmins:
    @pytest.mark.asyncio
    async def test_sends_to_all_admins(self, service, bot):
        await service._send_to_admins("test message")
        assert bot.send_message.call_count == 3
        bot.send_message.assert_any_call(111, "test message")
        bot.send_message.assert_any_call(222, "test message")
        bot.send_message.assert_any_call(333, "test message")

    @pytest.mark.asyncio
    async def test_error_one_admin_does_not_block_others(self, service, bot):
        bot.send_message.side_effect = [Exception("fail"), None, None]
        await service._send_to_admins("test message")
        assert bot.send_message.call_count == 3

    @pytest.mark.asyncio
    async def test_empty_admin_ids(self, bot):
        config = Config(bot_token="test", admin_ids=[])
        svc = NotificationService(bot, config)
        await svc._send_to_admins("test")
        bot.send_message.assert_not_called()


class TestNotifyNewBooking:
    @pytest.mark.asyncio
    async def test_sends_new_booking_notification(self, service, bot):
        user = _make_user()
        booking = _make_booking()
        await service.notify_new_booking(user, booking)
        assert bot.send_message.call_count == 3
        sent_text = bot.send_message.call_args_list[0][0][1]
        assert "Новая запись" in sent_text


class TestNotifyReplacement:
    @pytest.mark.asyncio
    async def test_sends_replacement_notification(self, service, bot):
        user = _make_user()
        cancelled = [
            _make_booking(booking_date=date(2025, 1, 20), booking_time=time(10, 0)),
            _make_booking(booking_date=date(2025, 1, 21), booking_time=time(11, 0)),
        ]
        new_booking = _make_booking(booking_date=date(2025, 1, 25), booking_time=time(15, 0))
        await service.notify_replacement(user, cancelled, new_booking)
        assert bot.send_message.call_count == 3
        sent_text = bot.send_message.call_args_list[0][0][1]
        assert "Замена записи" in sent_text
        assert "Отменены" in sent_text
        assert "Новая:" in sent_text
        assert "20.01" in sent_text
        assert "21.01" in sent_text
        assert "25.01" in sent_text

    @pytest.mark.asyncio
    async def test_replacement_contains_user_info(self, service, bot):
        user = _make_user(telegram_id=777, username="bob")
        cancelled = [_make_booking()]
        new_booking = _make_booking()
        await service.notify_replacement(user, cancelled, new_booking)
        sent_text = bot.send_message.call_args_list[0][0][1]
        assert "@bob" in sent_text
        assert "777" in sent_text


class TestNotifyAdditional:
    @pytest.mark.asyncio
    async def test_sends_additional_notification(self, service, bot):
        user = _make_user()
        booking = _make_booking()
        await service.notify_additional(user, booking)
        assert bot.send_message.call_count == 3
        sent_text = bot.send_message.call_args_list[0][0][1]
        assert "Дополнительная запись" in sent_text
