from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


CONFIRM_ORDER_TEXT = "✅ Подтвердить покупку"
CANCEL_ORDER_TEXT = "❌ Отменить заказ"
PROVIDE_ADDRESS_IN_CHAT_TEXT = "💬 Сообщить адрес флористу в чате"

assortment_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🌹 Букеты")],
        [KeyboardButton(text="🌿 Композиции")],
        [KeyboardButton(text="🎈 Воздушные шары")],
        [KeyboardButton(text="📜 История заказов")],
        [KeyboardButton(text="⬅️ Главное меню")],
    ],
    resize_keyboard=True,
)


def product_order_keyboard(product_id: int) -> InlineKeyboardMarkup:
    """ID в callback позволяет заказать именно показанную карточку."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🛒 Заказать",
                    callback_data=f"order_product:{product_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Вернуться к категориям",
                    callback_data="assortment_back",
                )
            ]
        ]
    )


def addon_yes_no_keyboard(prefix: str) -> InlineKeyboardMarkup:
    """Две компактные inline-кнопки для шага выбора дополнения."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да", callback_data=f"{prefix}:yes"),
                InlineKeyboardButton(text="Нет", callback_data=f"{prefix}:no"),
            ]
        ]
    )


addon_balloons_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="🎈 Фольгированные", callback_data="addon_balloons:gel")],
        [InlineKeyboardButton(text="🎉 Латексные", callback_data="addon_balloons:latex")],
        [InlineKeyboardButton(text="🎈 Оба варианта", callback_data="addon_balloons:both")],
        [InlineKeyboardButton(text="Без шариков", callback_data="addon_balloons:no")],
    ]
)


preorder_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📝 Сделать предзаказ",
                callback_data="make_preorder",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data="cancel_preorder",
            )
        ],
    ]
)


order_dialog_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=CONFIRM_ORDER_TEXT)],
        [KeyboardButton(text=CANCEL_ORDER_TEXT)],
    ],
    resize_keyboard=True,
)


delivery_details_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=PROVIDE_ADDRESS_IN_CHAT_TEXT)],
        [KeyboardButton(text=CANCEL_ORDER_TEXT)],
    ],
    resize_keyboard=True,
    input_field_placeholder="Введите адрес и актуальные данные...",
)
