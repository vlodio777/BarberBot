import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.reply import get_start_keyboard, get_remove_keyboard
from app.keyboards.inline import get_services_keyboard
from app.repositories.user_repo import UserRepository
from app.states import BookingStates

logger = logging.getLogger(__name__)

router = Router()

WELCOME_TEXT = (
    "Добро пожаловать в барбершоп! ✂️\n"
    "Нажмите «Начать» для записи."
)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()
    user_repo = UserRepository(session)
    user = message.from_user
    await user_repo.create_or_update(
        telegram_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
    )
    await session.commit()
    logger.info(f"User {user.id} started bot")
    await message.answer(WELCOME_TEXT, reply_markup=get_start_keyboard())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is not None:
        await state.clear()
        await message.answer("Запись отменена.", reply_markup=get_start_keyboard())
    else:
        await message.answer(
            "Нет активного сценария.", reply_markup=get_start_keyboard()
        )


@router.message(F.text == "Начать")
async def btn_start(message: Message, state: FSMContext):
    await state.set_state(BookingStates.choosing_service)
    await message.answer(
        "Выберите услугу:",
        reply_markup=get_remove_keyboard(),
    )
    await message.answer(
        "Доступные услуги:",
        reply_markup=get_services_keyboard(),
    )
