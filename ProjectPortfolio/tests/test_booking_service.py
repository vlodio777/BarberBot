import pytest
from datetime import date, time

from sqlalchemy import select, func

from app.models import User, Booking
from app.services.booking_service import BookingService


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


async def test_try_book_occupied_slot_returns_none(
    booking_service: BookingService, session
):
    """
    try_book on an already occupied slot returns None.
    Only one active booking exists on that slot in the DB.
    Validates: Requirements 9.3, 9.5
    """
    user = await _create_user(session)
    target = date(2025, 6, 15)
    slot = time(14, 0)

    # First booking should succeed
    first = await booking_service.try_book(user.id, "Стрижка", 1500, target, slot)
    assert first is not None
    assert first.status == "active"

    # Second booking on the same slot should fail
    second = await booking_service.try_book(user.id, "Стрижка + борода", 2200, target, slot)
    assert second is None

    # Verify exactly one active booking on that slot
    result = await session.execute(
        select(func.count()).select_from(Booking).where(
            Booking.booking_date == target,
            Booking.booking_time == slot,
            Booking.status == "active",
        )
    )
    assert result.scalar() == 1


async def test_cancel_and_rebook_conflict_rollback(
    booking_service: BookingService, session
):
    """
    cancel_and_rebook when the new slot is occupied by another user
    returns None and old bookings remain active (rollback).
    Validates: Requirements 11.3, 9.5
    """
    user_a = await _create_user(session, telegram_id=1001)
    user_b = await _create_user(session, telegram_id=1002)

    slot_x = time(10, 0)
    slot_y = time(12, 0)
    target = date(2025, 6, 15)

    # User A books slot X
    booking_a = await booking_service.try_book(
        user_a.id, "Стрижка", 1500, target, slot_x
    )
    assert booking_a is not None

    # User B books slot Y (occupies it)
    booking_b = await booking_service.try_book(
        user_b.id, "Стрижка + борода", 2200, target, slot_y
    )
    assert booking_b is not None

    # User A tries to cancel_and_rebook to slot Y (occupied by B) → should fail
    result = await booking_service.cancel_and_rebook(
        user_id=user_a.id,
        booking_ids=[booking_a.id],
        service_name="Детская стрижка",
        service_price=1200,
        booking_date=target,
        booking_time=slot_y,
    )
    assert result is None

    # After rollback, user A's booking should still be active
    await session.refresh(booking_a)
    assert booking_a.status == "active"


async def test_cancel_and_rebook_success(
    booking_service: BookingService, session
):
    """
    Successful cancel_and_rebook: old bookings become cancelled,
    new booking is active.
    Validates: Requirements 11.3
    """
    user = await _create_user(session)
    target = date(2025, 6, 15)

    # Create two bookings for the user
    b1 = await booking_service.try_book(user.id, "Стрижка", 1500, target, time(10, 0))
    b2 = await booking_service.try_book(user.id, "Стрижка", 1500, date(2025, 6, 16), time(11, 0))
    assert b1 is not None
    assert b2 is not None

    # Cancel and rebook to a free slot
    new_slot = time(15, 0)
    new_booking = await booking_service.cancel_and_rebook(
        user_id=user.id,
        booking_ids=[b1.id, b2.id],
        service_name="Стрижка + борода",
        service_price=2200,
        booking_date=target,
        booking_time=new_slot,
    )
    assert new_booking is not None
    assert new_booking.status == "active"
    assert new_booking.booking_time == new_slot

    # Old bookings should be cancelled
    await session.refresh(b1)
    await session.refresh(b2)
    assert b1.status == "cancelled"
    assert b2.status == "cancelled"


async def test_create_or_update_user_twice_single_record(
    booking_service: BookingService, session
):
    """
    create_or_update called twice with the same telegram_id results in
    a single record and created_at is preserved.
    Validates: Requirements 2.1, 2.2
    """
    user1 = await booking_service.user_repo.create_or_update(
        telegram_id=5000,
        username="first_user",
        first_name="First",
        last_name="Last",
    )
    await session.commit()
    original_created_at = user1.created_at

    user2 = await booking_service.user_repo.create_or_update(
        telegram_id=5000,
        username="updated_user",
        first_name="Updated",
        last_name="Name",
    )
    await session.commit()

    # Should be the same record
    assert user2.telegram_id == 5000
    assert user2.username == "updated_user"
    assert user2.first_name == "Updated"

    # created_at must not change
    assert user2.created_at == original_created_at

    # Exactly one record with this telegram_id
    result = await session.execute(
        select(func.count()).select_from(User).where(User.telegram_id == 5000)
    )
    assert result.scalar() == 1
