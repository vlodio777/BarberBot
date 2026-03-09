"""Tests for app/models.py — schema and partial unique index."""

from datetime import date, time

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import User, Booking


async def test_tables_created(engine):
    """Tables 'users' and 'bookings' are created without errors."""
    async with engine.connect() as conn:
        table_names = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )
    assert "users" in table_names
    assert "bookings" in table_names


async def test_partial_unique_index_blocks_duplicate_active(session):
    """Two active bookings on the same date+time → IntegrityError."""
    user = User(telegram_id=1, username="u1", first_name="A", last_name="B")
    session.add(user)
    await session.flush()

    b1 = Booking(
        user_id=user.id,
        service_name="Стрижка",
        service_price=1500,
        booking_date=date(2025, 1, 15),
        booking_time=time(10, 0),
        status="active",
    )
    session.add(b1)
    await session.flush()

    b2 = Booking(
        user_id=user.id,
        service_name="Стрижка + борода",
        service_price=2200,
        booking_date=date(2025, 1, 15),
        booking_time=time(10, 0),
        status="active",
    )
    session.add(b2)

    with pytest.raises(IntegrityError):
        await session.flush()


async def test_cancelled_does_not_block_new_active(session):
    """A cancelled booking does not block a new active on the same slot."""
    user = User(telegram_id=2, username="u2", first_name="C", last_name="D")
    session.add(user)
    await session.flush()

    b1 = Booking(
        user_id=user.id,
        service_name="Стрижка",
        service_price=1500,
        booking_date=date(2025, 2, 20),
        booking_time=time(14, 0),
        status="active",
    )
    session.add(b1)
    await session.flush()

    # Cancel the first booking
    b1.status = "cancelled"
    await session.commit()

    # New active booking on the same slot should succeed
    b2 = Booking(
        user_id=user.id,
        service_name="Детская стрижка",
        service_price=1200,
        booking_date=date(2025, 2, 20),
        booking_time=time(14, 0),
        status="active",
    )
    session.add(b2)
    await session.flush()

    assert b2.id is not None
