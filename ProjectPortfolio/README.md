# Telegram-бот для записи в барбершоп

Бот для записи клиентов в барбершоп через Telegram. Пошаговый интерфейс с Inline-клавиатурами, FSM-управление диалогом, SQLite для хранения данных, уведомления администраторам.

## Стек

- Python 3.12+
- aiogram 3.x
- SQLAlchemy async + aiosqlite (SQLite)
- python-dotenv

## Установка

```bash
pip install -r requirements.txt
```

## Настройка

Скопируйте `.env.example` в `.env` и заполните:

```bash
cp .env.example .env
```

Обязательные переменные:
- `BOT_TOKEN` — токен бота от @BotFather
- `ADMIN_IDS` — ID администраторов через запятую (для уведомлений и команды /today)

## Запуск

```bash
python main.py
```

При первом запуске автоматически создаётся файл БД `barbershop.db`.

## Команды бота

- `/start` — приветствие и начало работы
- `/cancel` — отмена текущего сценария
- `/today` — список записей на сегодня (только для админов)

## Тесты

```bash
pytest
```
