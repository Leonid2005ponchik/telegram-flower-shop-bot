from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


CANCEL_ADMIN_REPLY_TEXT = "❌ Отмена ответа"
FINISH_DIALOG_TEXT = "✅ Завершить диалог"
CANCEL_CLIENT_REQUEST_TEXT = "❌ Отменить обращение"
FINISH_CLIENT_DIALOG_TEXT = "✅ Завершить диалог"


# Клавиатура админ-панели
admin_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📰 Добавить новость"),
            KeyboardButton(text="📋 Список новостей"),
        ],
        [
            KeyboardButton(text="🌸 Ассортимент"),
        ],
        [
            KeyboardButton(text="🎂 Именинники сегодня"),
            KeyboardButton(text="📝 Все отзывы"),
        ],
        [
            KeyboardButton(text="➕ Добавить администратора"),
            KeyboardButton(text="👥 Список администраторов"),
        ],
        [
            KeyboardButton(text="⬅️ Главное меню"),
        ],
    ],
    resize_keyboard=True,
    input_field_placeholder="Админ-панель..."
)




def take_client_keyboard(request_id: int) -> InlineKeyboardMarkup:
    """Кнопка содержит ID заявки, а не ID клиента."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌸 Взять клиента",
                    callback_data=f"take_request:{request_id}"
                )
            ]
        ]
    )


def active_chat_keyboard(request_id: int) -> InlineKeyboardMarkup:
    """Действия флориста для уже назначенного диалога."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✍️ Ответить клиенту",
                    callback_data=f"reply_request:{request_id}"
                ),
                InlineKeyboardButton(
                    text="✅ Завершить диалог",
                    callback_data=f"close_request:{request_id}"
                )
            ]
        ]
    )


def delivered_order_keyboard(request_id: int) -> InlineKeyboardMarkup:
    """Флорист отмечает реальную доставку отдельно от подтверждения покупки."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📦 Цветы доставлены",
                    callback_data=f"mark_delivered:{request_id}",
                )
            ]
        ]
    )




cancel_admin_reply = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text=CANCEL_ADMIN_REPLY_TEXT
            )
        ],
        [
            KeyboardButton(
                text=FINISH_DIALOG_TEXT
            )
        ]
    ],
    resize_keyboard=True
)


add_admin_cancel_menu = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Отменить")]],
    resize_keyboard=True,
)


cancel_client_request_menu = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=CANCEL_CLIENT_REQUEST_TEXT)]],
    resize_keyboard=True,
)


client_dialog_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=CANCEL_CLIENT_REQUEST_TEXT)],
        [KeyboardButton(text=FINISH_CLIENT_DIALOG_TEXT)],
    ],
    resize_keyboard=True,
)
