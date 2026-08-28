from aiogram.types import KeyboardButton, ReplyKeyboardMarkup # создание кнопок обращения 

from data.admins import is_admin
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def get_main_menu(is_admin=False):

    keyboard = [
        [
            KeyboardButton(text="💐 Ассортимент"),
            KeyboardButton(text="🏪 О магазине"),
        ],
        [
            KeyboardButton(text="🚚 Доставка"),
            KeyboardButton(text="📞 Контакты"),
        ],
        [
            KeyboardButton(text="🕒 Режим работы"),
            KeyboardButton(text="🌱 Уход за цветами"),
        ],
        [
            KeyboardButton(text="❓ FAQ"),
            KeyboardButton(text="👤 Личный кабинет")
        ],
        [
            KeyboardButton(text="⭐ Отзывы клиентов"),
        ],
        [
            KeyboardButton(text="🌸 Позвать флориста"),
        ]
    ]


    if is_admin:
        keyboard.append(
            [
                KeyboardButton(text="🔐 Админ-панель")
            ]
        )


    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        input_field_placeholder="Выберите интересующий раздел..."
    )

def get_menu_for_user(user_id: int) -> ReplyKeyboardMarkup:
    """
    Возвращает главное меню с учетом прав пользователя.
    """
    return get_main_menu(
        is_admin=is_admin(user_id)
    )
