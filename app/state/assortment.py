from aiogram.fsm.state import State, StatesGroup


class AssortmentStates(StatesGroup):
    category = State()
    title = State()
    photo = State()
    composition = State()
    description = State()
    price = State()

    save = State()  

    # Отдельные состояния не позволяют глобальным текстам категорий и кнопкам
    # управления попасть в административные обработчики вне нужного сценария.
    list_category = State()
    manage = State()

    delete_id = State()
    confirm_delete = State()
    edit_menu = State()
    edit_id = State()
    edit_title = State()
    edit_photo = State()
    edit_composition = State()
    edit_description = State()
    edit_price = State()
    publish_id = State()
    publish_confirm = State()
    offline_sale_id = State()
    offline_sale_confirm = State()
    unpublish_id = State()
    unpublish_confirm = State()


class ClientAssortmentStates(StatesGroup):
    """Отделяет клиентский выбор категории от одноимённых админских кнопок."""

    category = State()
    viewing = State()
    addon_card = State()
    addon_balloons = State()
    addon_packaging = State()
    addon_delivery = State()
    preorder_confirmation = State()
    delivery_details = State()
