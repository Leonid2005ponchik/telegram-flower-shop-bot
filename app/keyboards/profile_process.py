from aiogram.types import ReplyKeyboardMarkup, KeyboardButton # для кнопок: текстовая клавиатура 
# сами кнопки 
profile_process_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="⏭️ Пропустить"),
            KeyboardButton(text="❌ Отменить"),
        ]
    ],
    resize_keyboard=True
)

from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

profile_required_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="❌ Отменить")
        ]
    ],
    resize_keyboard=True
)