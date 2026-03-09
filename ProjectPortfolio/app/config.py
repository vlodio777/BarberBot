from dataclasses import dataclass, field
from dotenv import load_dotenv
import os
import sys

SERVICES: list[dict] = [
    {"name": "Стрижка", "price": 1500},
    {"name": "Стрижка + борода", "price": 2200},
    {"name": "Детская стрижка", "price": 1200},
]

WORK_HOURS: list[int] = list(range(10, 21))  # 10:00 — 20:00 включительно
TIMEZONE: str = "Europe/Moscow"
BOOKING_DAYS_AHEAD: int = 7


@dataclass
class Config:
    bot_token: str
    admin_ids: list[int] = field(default_factory=list)


def load_config() -> Config:
    load_dotenv()
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        print("Ошибка: BOT_TOKEN не задан в .env")
        sys.exit(1)
    admin_ids_raw = os.getenv("ADMIN_IDS", "")
    admin_ids = [int(x.strip()) for x in admin_ids_raw.split(",") if x.strip()]
    return Config(bot_token=bot_token, admin_ids=admin_ids)
