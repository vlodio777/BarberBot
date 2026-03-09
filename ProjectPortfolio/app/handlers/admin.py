import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Config
from app.repositories.booking_repo import BookingRepository
from app.utils.datetime_utils import today_msk, format_date_with_weekday

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command("today"))
async def cmd_today(message: Message, session: AsyncSession, config: Config):
    if message.from_user.id not in config.admin_ids:
        await message.answer("⛔ Доступ запрещён.")
        return

    today = today_msk()
    repo = BookingRepository(session)
    bookings = await repo.get_today_bookings(today)

    if not bookings:
        await message.answer(f"📋 Записей на {format_date_with_weekday(today)} нет.")
        return

    lines = [f"📋 Записи на {format_date_with_weekday(today)}:\n"]
    for b in bookings:
        user = b.user
        username = f"@{user.username}" if user.username else "нет username"
        name = f"{user.first_name or ''} {user.last_name or ''}".strip() or "—"
        lines.append(
            f"  {b.booking_time.strftime('%H:%M')} — {b.service_name} | "
            f"{name} ({username}), id: {user.telegram_id}"
        )
    await message.answer("\n".join(lines))
