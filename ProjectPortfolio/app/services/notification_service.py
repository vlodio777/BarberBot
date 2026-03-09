import logging

from aiogram import Bot

from app.config import Config
from app.models import Booking, User
from app.utils.datetime_utils import format_date_with_weekday

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, bot: Bot, config: Config):
        self._bot = bot
        self._config = config

    async def _send_to_admins(self, text: str) -> None:
        for admin_id in self._config.admin_ids:
            try:
                await self._bot.send_message(admin_id, text)
            except Exception as e:
                logger.error(f"Failed to send notification to admin {admin_id}: {e}")

    def _get_username_display(self, user: User) -> str:
        return f"@{user.username}" if user.username else "нет username"

    def _format_admin_message(self, event_type: str, user: User, booking: Booking) -> str:
        username_display = self._get_username_display(user)
        date_str = format_date_with_weekday(booking.booking_date)
        time_str = booking.booking_time.strftime("%H:%M")
        return (
            f"📋 {event_type}\n"
            f"👤 {user.first_name or ''} {user.last_name or ''} ({username_display})\n"
            f"🆔 {user.telegram_id}\n"
            f"✂️ {booking.service_name} — {booking.service_price} ₽\n"
            f"📅 {date_str}, {time_str}"
        )

    async def notify_new_booking(self, user: User, booking: Booking) -> None:
        text = self._format_admin_message("Новая запись", user, booking)
        await self._send_to_admins(text)

    async def notify_replacement(
        self, user: User, cancelled: list[Booking], new_booking: Booking
    ) -> None:
        lines = ["📋 Замена записи"]
        username_display = self._get_username_display(user)
        lines.append(f"👤 {user.first_name or ''} {user.last_name or ''} ({username_display})")
        lines.append(f"🆔 {user.telegram_id}")
        lines.append("")
        lines.append("❌ Отменены:")
        for b in cancelled:
            date_str = format_date_with_weekday(b.booking_date)
            time_str = b.booking_time.strftime("%H:%M")
            lines.append(f"  • {date_str}, {time_str} — {b.service_name}")
        lines.append("")
        date_str = format_date_with_weekday(new_booking.booking_date)
        time_str = new_booking.booking_time.strftime("%H:%M")
        lines.append(
            f"✅ Новая: {date_str}, {time_str} — {new_booking.service_name} — {new_booking.service_price} ₽"
        )
        await self._send_to_admins("\n".join(lines))

    async def notify_additional(self, user: User, booking: Booking) -> None:
        text = self._format_admin_message("Дополнительная запись", user, booking)
        await self._send_to_admins(text)
