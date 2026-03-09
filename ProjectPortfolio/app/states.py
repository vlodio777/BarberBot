from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    choosing_service = State()
    confirming_service = State()
    choosing_date = State()
    choosing_time = State()
    confirming_booking = State()
    conflict_resolution = State()
