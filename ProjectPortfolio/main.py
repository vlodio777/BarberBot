import asyncio
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery

from app.config import load_config
from app.database import init_db, DbSessionMiddleware
from app.handlers import common, booking, conflict, admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

fallback_router = Router()


@fallback_router.callback_query()
async def fallback_callback(callback: CallbackQuery):
    logger.warning(f"Unhandled callback: {callback.data}")
    await callback.answer(
        "Произошла ошибка. Попробуйте начать заново с /start",
        show_alert=True,
    )


async def main():
    config = load_config()
    bot = Bot(token=config.bot_token)
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.middleware(DbSessionMiddleware())

    dp.include_router(common.router)
    dp.include_router(booking.router)
    dp.include_router(conflict.router)
    dp.include_router(admin.router)
    dp.include_router(fallback_router)  # последним — ловит всё остальное

    await init_db()
    logger.info("Database initialized")

    dp.workflow_data["config"] = config
    dp.workflow_data["bot"] = bot

    logger.info("Bot starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
