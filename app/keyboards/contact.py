from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

# поделится номером телефона 
contact_button = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="📞 Отправить мой номер",
                request_contact=True
            )
        ],
        [
            KeyboardButton(
                text="❌ Отменить"
            )
        ]
    ],
    resize_keyboard=True
)

