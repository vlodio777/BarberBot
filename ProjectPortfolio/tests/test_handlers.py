"""
Интеграционные/сценарные тесты обработчиков.

Тестируют обработчики напрямую, передавая мокированные aiogram-объекты
и реальную in-memory БД для проверки побочных эффектов.
"""

import pytest
from datetime import date, time, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Config, SERVICES
from app.models import User, Booking
from app.states import BookingStates
from app.callbacks import (
    ServiceCallback,
    ServiceConfirmCallback,
    DateCallback,
    TimeCallback,
    BookingConfirmCallback,
    ConflictCallback,
)
from app.handlers.common import cmd_start, cmd_cancel, btn_start
from app.handlers.booking import (
    on_service_selected,
    on_service_confirm,
    on_date_selected,
    on_time_selected,
    on_booking_confirm,
)
from app.handlers.conflict import on_conflict_action
from app.handlers.admin import cmd_today
from app.repositories.user_repo import UserRepository
from app.repositories.booking_repo import BookingRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_message(user_id: int = 100, username: str = "testuser",
                  first_name: str = "Иван", last_name: str = "Петров",
                  text: str = "") -> MagicMock:
    """Create a mocked aiogram Message."""
    msg = AsyncMock()
    msg.answer = AsyncMock()
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = first_name
    msg.from_user.last_name = last_name
    msg.text = text
    return msg


def _make_callback(user_id: int = 100, username: str = "testuser",
                   first_name: str = "Иван", last_name: str = "Петров") -> MagicMock:
    """Create a mocked aiogram CallbackQuery."""
    cb = AsyncMock()
    cb.answer = AsyncMock()
    cb.message = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.message.answer = AsyncMock()
    cb.from_user = MagicMock()
    cb.from_user.id = user_id
    cb.from_user.username = username
    cb.from_user.first_name = first_name
    cb.from_user.last_name = last_name
    # bot mock for notification service access
    cb.bot = MagicMock()
    cb.bot.__getitem__ = MagicMock(return_value=Config(bot_token="test", admin_ids=[]))
    cb.bot.send_message = AsyncMock()
    return cb


def _make_state() -> AsyncMock:
    """Create a mocked FSMContext that stores state in a dict."""
    state = AsyncMock()
    _data = {}
    _current_state = None

    async def set_state(s=None):
        nonlocal _current_state
        _current_state = s

    async def get_state():
        return _current_state

    async def clear():
        nonlocal _current_state
        _data.clear()
        _current_state = None

    async def update_data(**kwargs):
        _data.update(kwargs)

    async def get_data():
        return dict(_data)

    state.set_state = AsyncMock(side_effect=set_state)
    state.get_state = AsyncMock(side_effect=get_state)
    state.clear = AsyncMock(side_effect=clear)
    state.update_data = AsyncMock(side_effect=update_data)
    state.get_data = AsyncMock(side_effect=get_data)
    return state


# A fixed future date for tests (far enough in the future)
FUTURE_DATE = date.today() + timedelta(days=3)
FUTURE_TIME = time(14, 0)


# ---------------------------------------------------------------------------
# Test 1: /start → приветствие + Reply-клавиатура, пользователь создан в БД
# ---------------------------------------------------------------------------

class TestCmdStart:
    @pytest.mark.asyncio
    async def test_start_creates_user_and_sends_welcome(self, session: AsyncSession):
        msg = _make_message(user_id=12345, username="ivan", first_name="Иван", last_name="П")
        state = _make_state()

        await cmd_start(msg, state, session)

        # Check welcome message sent
        msg.answer.assert_called_once()
        call_args = msg.answer.call_args
        text = call_args[0][0] if call_args[0] else call_args[1].get("text", "")
        assert "барбершоп" in text.lower() or "Начать" in str(call_args)

        # Check reply keyboard is present
        reply_markup = call_args[1].get("reply_markup") if len(call_args) > 1 else call_args.kwargs.get("reply_markup")
        assert reply_markup is not None

        # Check user created in DB
        result = await session.execute(select(User).where(User.telegram_id == 12345))
        user = result.scalar_one_or_none()
        assert user is not None
        assert user.username == "ivan"
        assert user.first_name == "Иван"

    @pytest.mark.asyncio
    async def test_start_clears_fsm(self, session: AsyncSession):
        state = _make_state()
        # Set some state first
        await state.set_state(BookingStates.choosing_date)
        await state.update_data(service_name="Стрижка")

        msg = _make_message(user_id=111)
        await cmd_start(msg, state, session)

        state.clear.assert_called()


# ---------------------------------------------------------------------------
# Test 2: /cancel без FSM → сообщение «нет активного сценария»
# ---------------------------------------------------------------------------

class TestCmdCancel:
    @pytest.mark.asyncio
    async def test_cancel_without_fsm_shows_no_active_scenario(self, session: AsyncSession):
        msg = _make_message()
        state = _make_state()
        # No FSM state set → get_state returns None

        await cmd_cancel(msg, state)

        msg.answer.assert_called_once()
        call_text = msg.answer.call_args[0][0] if msg.answer.call_args[0] else ""
        assert "нет активного сценария" in call_text.lower() or "Нет активного" in call_text

        # Reply keyboard should be present
        reply_markup = msg.answer.call_args.kwargs.get("reply_markup")
        assert reply_markup is not None

    @pytest.mark.asyncio
    async def test_cancel_with_fsm_clears_state(self, session: AsyncSession):
        msg = _make_message()
        state = _make_state()
        await state.set_state(BookingStates.choosing_service)

        await cmd_cancel(msg, state)

        state.clear.assert_called()
        msg.answer.assert_called_once()
        call_text = msg.answer.call_args[0][0]
        # Should mention cancellation, not "no active scenario"
        assert "отмен" in call_text.lower() or "Запись отменена" in call_text


# ---------------------------------------------------------------------------
# Test 3: «Начать» → ReplyKeyboardRemove + Inline-клавиатура услуг + FSM
# ---------------------------------------------------------------------------

class TestBtnStart:
    @pytest.mark.asyncio
    async def test_nachat_shows_services_and_sets_fsm(self, session: AsyncSession):
        msg = _make_message(text="Начать")
        state = _make_state()

        await btn_start(msg, state)

        # Should have two answer calls: one with ReplyKeyboardRemove, one with inline services
        assert msg.answer.call_count == 2

        # First call: ReplyKeyboardRemove
        first_call = msg.answer.call_args_list[0]
        first_markup = first_call.kwargs.get("reply_markup")
        from aiogram.types import ReplyKeyboardRemove
        assert isinstance(first_markup, ReplyKeyboardRemove)

        # Second call: inline keyboard with services
        second_call = msg.answer.call_args_list[1]
        second_markup = second_call.kwargs.get("reply_markup")
        assert second_markup is not None
        # Check it has inline keyboard buttons (services)
        assert hasattr(second_markup, "inline_keyboard")
        assert len(second_markup.inline_keyboard) >= 3  # 3 services

        # FSM should be set to choosing_service
        state.set_state.assert_called()
        last_state_call = state.set_state.call_args_list[-1]
        assert last_state_call[0][0] == BookingStates.choosing_service


# ---------------------------------------------------------------------------
# Test 4: Полный сценарий записи
# ---------------------------------------------------------------------------

class TestFullBookingScenario:
    """
    Полный сценарий: услуга → дата → время → подтверждение → запись создана,
    FSM очищен, Reply-клавиатура восстановлена.
    """

    @pytest.mark.asyncio
    async def test_full_booking_flow(self, session: AsyncSession):
        user_id = 200
        # Step 0: Create user in DB (as /start would)
        user_repo = UserRepository(session)
        user = await user_repo.create_or_update(
            telegram_id=user_id, username="client", first_name="Клиент", last_name="Тест"
        )
        await session.commit()

        state = _make_state()

        # Step 1: Select service (index=0 → Стрижка, 1500)
        cb = _make_callback(user_id=user_id)
        callback_data = ServiceCallback(index=0)
        await on_service_selected(cb, callback_data, state)

        # Verify FSM state and data
        assert (await state.get_state()) == BookingStates.confirming_service
        data = await state.get_data()
        assert data["service_name"] == "Стрижка"
        assert data["service_price"] == 1500

        # Step 2: Confirm service → show dates
        cb2 = _make_callback(user_id=user_id)
        confirm_data = ServiceConfirmCallback(action="continue")

        with patch("app.handlers.booking.BookingService") as MockBS:
            mock_service = AsyncMock()
            mock_service.get_available_dates.return_value = [FUTURE_DATE]
            MockBS.return_value = mock_service

            await on_service_confirm(cb2, confirm_data, state, session)

        assert (await state.get_state()) == BookingStates.choosing_date

        # Step 3: Select date
        cb3 = _make_callback(user_id=user_id)
        date_data = DateCallback(date=FUTURE_DATE.isoformat())

        with patch("app.handlers.booking.BookingService") as MockBS:
            mock_service = AsyncMock()
            mock_service.get_available_times.return_value = [FUTURE_TIME]
            MockBS.return_value = mock_service

            await on_date_selected(cb3, date_data, state, session)

        assert (await state.get_state()) == BookingStates.choosing_time

        # Step 4: Select time
        cb4 = _make_callback(user_id=user_id)
        time_data = TimeCallback(time=FUTURE_TIME.strftime("%H-%M"))
        await on_time_selected(cb4, time_data, state)

        assert (await state.get_state()) == BookingStates.confirming_booking
        data = await state.get_data()
        assert data["booking_time"] == FUTURE_TIME.strftime("%H:%M")

        # Step 5: Confirm booking → booking created
        cb5 = _make_callback(user_id=user_id)
        book_confirm = BookingConfirmCallback(action="continue")

        # Create a real booking object for the mock to return
        mock_booking = Booking()
        mock_booking.id = 1
        mock_booking.user_id = user.id
        mock_booking.service_name = "Стрижка"
        mock_booking.service_price = 1500
        mock_booking.booking_date = FUTURE_DATE
        mock_booking.booking_time = FUTURE_TIME
        mock_booking.status = "active"

        with patch("app.handlers.booking.BookingService") as MockBS, \
             patch("app.handlers.booking.UserRepository") as MockUR:
            mock_service = AsyncMock()
            mock_service.get_active_future_bookings.return_value = []
            mock_service.try_book.return_value = mock_booking
            MockBS.return_value = mock_service

            mock_user_repo = AsyncMock()
            mock_user_repo.get_by_telegram_id.return_value = user
            MockUR.return_value = mock_user_repo

            test_config = Config(bot_token="test", admin_ids=[])
            await on_booking_confirm(cb5, book_confirm, state, session, test_config)

        # FSM should be cleared
        assert (await state.get_state()) is None

        # Confirmation message sent
        cb5.message.edit_text.assert_called_once()
        confirm_text = cb5.message.edit_text.call_args[0][0]
        assert "подтверждена" in confirm_text.lower() or "✅" in confirm_text

        # Reply keyboard restored
        cb5.message.answer.assert_called_once()
        reply_call = cb5.message.answer.call_args
        reply_markup = reply_call.kwargs.get("reply_markup") or (reply_call[1].get("reply_markup") if len(reply_call) > 1 else None)
        assert reply_markup is not None


# ---------------------------------------------------------------------------
# Test 5: Конфликт повторной записи → «Отменить существующие»
# ---------------------------------------------------------------------------

class TestConflictCancelExisting:
    @pytest.mark.asyncio
    async def test_cancel_existing_cancels_old_creates_new(self, session: AsyncSession):
        user_id = 300
        # Create user
        user_repo = UserRepository(session)
        user = await user_repo.create_or_update(
            telegram_id=user_id, username="conflict_user",
            first_name="Тест", last_name="Конфликт"
        )
        await session.commit()

        # Create an existing active booking
        booking_repo = BookingRepository(session)
        old_date = FUTURE_DATE + timedelta(days=1)
        old_booking = await booking_repo.create_booking(
            user_id=user.id,
            service_name="Стрижка",
            service_price=1500,
            booking_date=old_date,
            booking_time=time(10, 0),
        )
        await session.commit()

        # Set up FSM state as if user is in conflict_resolution
        state = _make_state()
        new_date = FUTURE_DATE + timedelta(days=2)
        new_time = time(15, 0)
        await state.set_state(BookingStates.conflict_resolution)
        await state.update_data(
            service_name="Стрижка + борода",
            service_price=2200,
            booking_date=new_date.isoformat(),
            booking_time=new_time.strftime("%H:%M"),
        )

        cb = _make_callback(user_id=user_id)
        conflict_data = ConflictCallback(action="cancel_existing")

        # Mock the new booking returned by cancel_and_rebook
        new_booking = Booking()
        new_booking.id = 99
        new_booking.user_id = user.id
        new_booking.service_name = "Стрижка + борода"
        new_booking.service_price = 2200
        new_booking.booking_date = new_date
        new_booking.booking_time = new_time
        new_booking.status = "active"

        with patch("app.handlers.conflict.BookingService") as MockBS, \
             patch("app.handlers.conflict.UserRepository") as MockUR:
            mock_service = AsyncMock()
            mock_service.get_active_future_bookings.return_value = [old_booking]
            mock_service.cancel_and_rebook.return_value = new_booking
            MockBS.return_value = mock_service

            mock_user_repo = AsyncMock()
            mock_user_repo.get_by_telegram_id.return_value = user
            MockUR.return_value = mock_user_repo

            test_config = Config(bot_token="test", admin_ids=[])
            await on_conflict_action(cb, conflict_data, state, session, test_config)

        # FSM should be cleared
        assert (await state.get_state()) is None

        # Confirmation message
        cb.message.edit_text.assert_called_once()
        text = cb.message.edit_text.call_args[0][0]
        assert "отменены" in text.lower() or "подтверждена" in text.lower()

        # Reply keyboard restored
        cb.message.answer.assert_called_once()

        # Verify cancel_and_rebook was called with old booking ids
        mock_service.cancel_and_rebook.assert_called_once()
        call_kwargs = mock_service.cancel_and_rebook.call_args
        assert old_booking.id in call_kwargs.kwargs.get("booking_ids", call_kwargs[1].get("booking_ids", []))

    @pytest.mark.asyncio
    async def test_cancel_existing_with_real_db(self, session: AsyncSession):
        """End-to-end test using real DB: old bookings cancelled, new one active."""
        from app.services.booking_service import BookingService

        user_repo = UserRepository(session)
        user = await user_repo.create_or_update(
            telegram_id=400, username="real_test",
            first_name="Реал", last_name="Тест"
        )
        await session.commit()

        booking_repo = BookingRepository(session)
        # Create two old active bookings
        old1 = await booking_repo.create_booking(
            user_id=user.id, service_name="Стрижка", service_price=1500,
            booking_date=FUTURE_DATE, booking_time=time(10, 0),
        )
        old2 = await booking_repo.create_booking(
            user_id=user.id, service_name="Стрижка", service_price=1500,
            booking_date=FUTURE_DATE, booking_time=time(11, 0),
        )
        await session.commit()

        # Use real BookingService to cancel and rebook
        svc = BookingService(session)
        new_date = FUTURE_DATE + timedelta(days=1)
        new_booking = await svc.cancel_and_rebook(
            user_id=user.id,
            booking_ids=[old1.id, old2.id],
            service_name="Стрижка + борода",
            service_price=2200,
            booking_date=new_date,
            booking_time=time(15, 0),
        )

        assert new_booking is not None
        assert new_booking.status == "active"

        # Refresh old bookings from DB
        await session.refresh(old1)
        await session.refresh(old2)
        assert old1.status == "cancelled"
        assert old2.status == "cancelled"


# ---------------------------------------------------------------------------
# Test 6: /today для админа и не-админа
# ---------------------------------------------------------------------------

class TestCmdToday:
    @pytest.mark.asyncio
    async def test_today_admin_sees_bookings(self, session: AsyncSession):
        admin_id = 500
        config = Config(bot_token="test", admin_ids=[admin_id])

        # Create user and booking for today
        user_repo = UserRepository(session)
        user = await user_repo.create_or_update(
            telegram_id=600, username="client1",
            first_name="Клиент", last_name="Один"
        )
        await session.commit()

        booking_repo = BookingRepository(session)
        from app.utils.datetime_utils import today_msk
        today = today_msk()
        await booking_repo.create_booking(
            user_id=user.id, service_name="Стрижка", service_price=1500,
            booking_date=today, booking_time=time(14, 0),
        )
        await session.commit()

        msg = _make_message(user_id=admin_id)
        await cmd_today(msg, session, config)

        msg.answer.assert_called_once()
        text = msg.answer.call_args[0][0]
        assert "14:00" in text
        assert "Стрижка" in text
        assert "Клиент" in text

    @pytest.mark.asyncio
    async def test_today_non_admin_denied(self, session: AsyncSession):
        non_admin_id = 999
        config = Config(bot_token="test", admin_ids=[500])

        msg = _make_message(user_id=non_admin_id)
        await cmd_today(msg, session, config)

        msg.answer.assert_called_once()
        text = msg.answer.call_args[0][0]
        assert "запрещён" in text.lower() or "⛔" in text

    @pytest.mark.asyncio
    async def test_today_admin_no_bookings(self, session: AsyncSession):
        admin_id = 500
        config = Config(bot_token="test", admin_ids=[admin_id])

        msg = _make_message(user_id=admin_id)
        await cmd_today(msg, session, config)

        msg.answer.assert_called_once()
        text = msg.answer.call_args[0][0]
        assert "нет" in text.lower() or "Нет" in text
