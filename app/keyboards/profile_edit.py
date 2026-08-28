from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


edit_profile_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="👤 Имя"
            )
        ],
        [
            KeyboardButton(
                text="🎂 День рождения"
            )
        ],
        [
            KeyboardButton(
                text="🌸 Любимые цветы"
            )
        ],
        [
            KeyboardButton(
                text="📅 Важные даты"
            )
        ],
        [
            KeyboardButton(
                text="💬 Комментарий"
            )
        ],
        [
            KeyboardButton(
                text="🔙 Вернуться в профиль"
            )
        ]
    ],
    resize_keyboard=True
)