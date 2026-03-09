import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.database import Base
# Ensure model metadata is populated
import app.models  # noqa: F401


@pytest_asyncio.fixture
async def engine():
    """In-memory SQLite engine for testing."""
    eng = create_async_engine("sqlite+aiosqlite://", echo=False)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(autouse=True)
async def tables(engine):
    """Create all tables before each test, drop after."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def session(engine):
    """Async session for each test."""
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as sess:
        yield sess


@pytest_asyncio.fixture
def user_repo(session):
    """UserRepository backed by the test session."""
    from app.repositories.user_repo import UserRepository
    return UserRepository(session)


@pytest_asyncio.fixture
def booking_repo(session):
    """BookingRepository backed by the test session."""
    from app.repositories.booking_repo import BookingRepository
    return BookingRepository(session)


@pytest_asyncio.fixture
def booking_service(session):
    """BookingService wired to the test session."""
    from app.services.booking_service import BookingService
    return BookingService(session)
