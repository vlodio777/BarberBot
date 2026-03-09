import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text

from app.database import Base, init_db, engine, async_session


@pytest_asyncio.fixture
async def in_memory_engine():
    """Создаёт in-memory SQLite engine для тестов."""
    eng = create_async_engine("sqlite+aiosqlite://", echo=False)
    yield eng
    await eng.dispose()


class TestBase:
    def test_base_is_declarative_base(self):
        from sqlalchemy.orm import DeclarativeBase
        assert issubclass(Base, DeclarativeBase)


class TestInitDb:
    @pytest.mark.asyncio
    async def test_init_db_creates_tables(self, in_memory_engine):
        """init_db() создаёт таблицы через Base.metadata.create_all."""
        # Подменяем engine модуля на in-memory для теста
        import app.database as db_module
        original_engine = db_module.engine
        db_module.engine = in_memory_engine
        try:
            await init_db()

            async with in_memory_engine.connect() as conn:
                result = await conn.execute(
                    text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                )
                tables = [row[0] for row in result.fetchall()]

            # На данном этапе Base пуст (модели ещё не определены в задаче 2.1),
            # но init_db() должна отработать без ошибок
            assert isinstance(tables, list)
        finally:
            db_module.engine = original_engine


class TestModuleLevelObjects:
    def test_engine_exists(self):
        assert engine is not None

    def test_async_session_exists(self):
        assert async_session is not None

    def test_async_session_is_sessionmaker(self):
        from sqlalchemy.ext.asyncio import async_sessionmaker
        assert isinstance(async_session, async_sessionmaker)

    def test_database_url_default(self):
        from app.database import DATABASE_URL
        # По умолчанию (без переменной окружения) — sqlite+aiosqlite:///barbershop.db
        assert "sqlite+aiosqlite" in DATABASE_URL
