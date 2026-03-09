import pytest
from datetime import date, time

from app.models import User
from app.repositories.booking_repo import BookingRepository


pytestmark = pytest.mark.asyncio


async def _create_user(session, telegram_id: int = 1000) -> User:
    """Helper: create a User needed for foreign key."""
    user = User(
        telegram_id=telegram_id,
        username="testuser",
        first_name="Test",
        last_name="User",
    )
    session.add(user)
    await session.flush()
    return user


async def test_get_today_bookings_returns_only_active_sorted_by_time(
    booking_repo: BookingRepository, session
):
    """
    get_today_bookings returns only active bookings for the given date,
    sorted by booking_time ascending. Cancelled bookings are excluded.
    Validates: Requirements 7.3, 13.1
    """
    user = await _create_user(session)
    target = date(2025, 3, 15)
    other_date = date(2025, 3, 16)

    # Active bookings on target date (out of order to verify sorting)
    b1 = await booking_repo.create_booking(user.id, "Стрижка", 1500, target, time(14, 0))
    b2 = await booking_repo.create_booking(user.id, "Стрижка", 1500, target, time(10, 0))
    b3 = await booking_repo.create_booking(user.id, "Стрижка", 1500, target, time(18, 0))

    # Cancelled booking on target date — should be excluded
    cancelled = await booking_repo.create_booking(user.id, "Стрижка", 1500, target, time(12, 0))
    cancelled.status = "cancelled"
    await session.flush()

    # Active booking on a different date — should be excluded
    await booking_repo.create_booking(user.id, "Стрижка", 1500, other_date, time(11, 0))

    await session.commit()

    result = await booking_repo.get_today_bookings(target)

    assert len(result) == 3
    assert result[0].booking_time == time(10, 0)
    assert result[1].booking_time == time(14, 0)
    assert result[2].booking_time == time(18, 0)
    # All returned bookings are active
    assert all(b.status == "active" for b in result)
    # All returned bookings are on the target date
    assert all(b.booking_date == target for b in result)


async def test_create_booking_then_is_slot_available_returns_false(
    booking_repo: BookingRepository, session
):
    """
    After create_booking, is_slot_available returns False for the occupied slot.
    Validates: Requirements 9.5, 16.3
    """
    user = await _create_user(session)
    target = date(2025, 3, 15)
    slot_time = time(15, 0)

    # Slot should be available before booking
    assert await booking_repo.is_slot_available(target, slot_time) is True

    await booking_repo.create_booking(user.id, "Стрижка + борода", 2200, target, slot_time)
    await session.commit()

    # Slot should be unavailable after booking
    assert await booking_repo.is_slot_available(target, slot_time) is False


async def test_cancel_bookings_frees_slot_for_new_active(
    booking_repo: BookingRepository, session
):
    """
    cancel_bookings changes status to cancelled. A cancelled booking does not
    block a new active booking on the same slot.
    Validates: Requirements 9.5, 16.3
    """
    user = await _create_user(session)
    target = date(2025, 3, 15)
    slot_time = time(16, 0)

    # Create and commit an active booking
    booking = await booking_repo.create_booking(user.id, "Детская стрижка", 1200, target, slot_time)
    await session.commit()

    # Slot is occupied
    assert await booking_repo.is_slot_available(target, slot_time) is False

    # Cancel the booking
    await booking_repo.cancel_bookings([booking.id])
    await session.commit()

    # Refresh to see updated status
    await session.refresh(booking)
    assert booking.status == "cancelled"

    # Slot is now available again
    assert await booking_repo.is_slot_available(target, slot_time) is True

    # Create a new active booking on the same slot — should succeed
    new_booking = await booking_repo.create_booking(
        user.id, "Стрижка", 1500, target, slot_time
    )
    await session.commit()

    assert new_booking.id is not None
    assert new_booking.status == "active"
    assert new_booking.booking_date == target
    assert new_booking.booking_time == slot_time
