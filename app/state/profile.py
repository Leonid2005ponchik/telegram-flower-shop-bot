from aiogram.fsm.state import StatesGroup, State # подключаем FSM автомат для состояний 


class ProfileStates(StatesGroup):
    name = State()
    birthday = State()
    favorite_flowers = State()
    phone = State()
    important_dates = State()
    comment = State()

class ProfileEditStates(StatesGroup):

    name = State()
    birthday = State()
    favorite_flowers = State()
    phone = State()
    important_dates = State()
    comment = State()