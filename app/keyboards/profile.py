from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


profile_new_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="📝 Заполнить профиль"
            )
        ],
        [
            KeyboardButton(
                text="⬅️ Главное меню"
            )
        ]
    ],
    resize_keyboard=True
)

profile_new_menu_only = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="⬅️ Главное меню"
            )
        ]
    ],
    resize_keyboard=True
)

profile_exist_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="👀 Мой профиль"
            )
        ],
        [
            KeyboardButton(
                text="✏️ Изменить профиль"
            )
        ],
        [
            KeyboardButton(
                text="⬅️ Главное меню"
            )
        ]
    ],
    resize_keyboard=True
)