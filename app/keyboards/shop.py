from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


shop_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="⬅️ Главное меню")
        ]
    ],
    resize_keyboard=True
)
