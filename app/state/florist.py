from aiogram.fsm.state import StatesGroup, State


class FloristStates(StatesGroup):

    waiting_message = State()
    waiting_support_message = State()
