from aiogram.fsm.state import StatesGroup, State

# состояние для новостей 
class NewsStates(StatesGroup):

    title = State()
    text = State()
    photo = State()

    edit_id = State()
    edit_field = State()
    edit_value = State()

    delete_id = State()
    delete_confirm = State()

    publish_id = State()
    publish_confirm = State()


class AdminStates(StatesGroup):

    waiting_answer = State()
    add_admin_id = State()
