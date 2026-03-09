import pytest
import pytest_asyncio

from app.repositories.user_repo import UserRepository


pytestmark = pytest.mark.asyncio


async def test_create_new_user(user_repo: UserRepository, session):
    """create_or_update creates a new user when telegram_id doesn't exist."""
    user = await user_repo.create_or_update(
        telegram_id=123456,
        username="john",
        first_name="John",
        last_name="Doe",
    )
    await session.commit()

    assert user.id is not None
    assert user.telegram_id == 123456
    assert user.username == "john"
    assert user.first_name == "John"
    assert user.last_name == "Doe"
    assert user.created_at is not None


async def test_get_by_telegram_id_found(user_repo: UserRepository, session):
    """get_by_telegram_id returns the user when it exists."""
    await user_repo.create_or_update(
        telegram_id=111, username="alice", first_name="Alice", last_name=None
    )
    await session.commit()

    found = await user_repo.get_by_telegram_id(111)
    assert found is not None
    assert found.telegram_id == 111
    assert found.username == "alice"


async def test_get_by_telegram_id_not_found(user_repo: UserRepository):
    """get_by_telegram_id returns None for non-existent telegram_id."""
    result = await user_repo.get_by_telegram_id(999999)
    assert result is None


async def test_upsert_updates_fields(user_repo: UserRepository, session):
    """create_or_update updates username/first_name/last_name on second call."""
    user1 = await user_repo.create_or_update(
        telegram_id=100, username="old_name", first_name="Old", last_name="Name"
    )
    await session.commit()

    user2 = await user_repo.create_or_update(
        telegram_id=100, username="new_name", first_name="New", last_name="Name2"
    )
    await session.commit()

    assert user2.telegram_id == 100
    assert user2.username == "new_name"
    assert user2.first_name == "New"
    assert user2.last_name == "Name2"


async def test_upsert_preserves_created_at(user_repo: UserRepository, session):
    """create_or_update does not change created_at on update."""
    user1 = await user_repo.create_or_update(
        telegram_id=200, username="u1", first_name="F1", last_name="L1"
    )
    await session.commit()
    original_created_at = user1.created_at

    user2 = await user_repo.create_or_update(
        telegram_id=200, username="u2", first_name="F2", last_name="L2"
    )
    await session.commit()

    assert user2.created_at == original_created_at


async def test_upsert_single_record(user_repo: UserRepository, session):
    """create_or_update with same telegram_id results in exactly one record."""
    await user_repo.create_or_update(
        telegram_id=300, username="a", first_name="A", last_name="A"
    )
    await session.commit()

    await user_repo.create_or_update(
        telegram_id=300, username="b", first_name="B", last_name="B"
    )
    await session.commit()

    from sqlalchemy import select, func
    from app.models import User

    result = await session.execute(
        select(func.count()).select_from(User).where(User.telegram_id == 300)
    )
    count = result.scalar()
    assert count == 1
