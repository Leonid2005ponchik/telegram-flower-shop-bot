from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


admin_assortment_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Добавить товар")
        ],
        [
            KeyboardButton(text="📋 Список товаров")
        ],
        [
            KeyboardButton(text="⬅️ В главную админ-панель")
        ]
    ],
    resize_keyboard=True
)


category_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="🌹 Букеты")
        ],
        [
            KeyboardButton(text="🌿 Композиции")
        ],
        [
            KeyboardButton(text="🎈 Воздушные шары")
        ],
        [
            KeyboardButton(text="⬅️ В меню ассортимента")
        ]
    ],
    resize_keyboard=True
)



product_manage_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📢 Опубликовать товар")
        ],
        [
            KeyboardButton(text="📥 Снять с публикации")
        ],
        [
            KeyboardButton(text="🏪 Продан в магазине")
        ],
        [
            KeyboardButton(text="✏️ Изменить товар"),
            KeyboardButton(text="🗑 Удалить товар")
        ],
        [
            KeyboardButton(text="⬅️ К списку товаров")
        ]
    ],
    resize_keyboard=True
)



save_product_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="✅ Сохранить товар")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)



delete_confirm_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="✅ Да, удалить")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)

edit_product_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📌 Название")
        ],
        [
            KeyboardButton(text="📸 Фото")
        ],
        [
            KeyboardButton(text="🌿 Состав")
        ],
        [
            KeyboardButton(text="📝 Описание")
        ],
        [
            KeyboardButton(text="💰 Цена")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)

edit_product_menu_without_photo = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📌 Название")
        ],
        [
            KeyboardButton(text="🌿 Состав")
        ],
        [
            KeyboardButton(text="📝 Описание")
        ],
        [
            KeyboardButton(text="💰 Цена")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)

edit_product_menu_without_description = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📌 Название")
        ],
        [
            KeyboardButton(text="📸 Фото")
        ],
        [
            KeyboardButton(text="🌿 Состав")
        ],
        [
            KeyboardButton(text="💰 Цена")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
)

edit_product_menu_without_all = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📌 Название")
        ],
        [
            KeyboardButton(text="🌿 Состав")
        ],
        [
            KeyboardButton(text="💰 Цена")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
)


photo_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="⏭ Пропустить фото для добавления")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)

description_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="⏭ Пропустить описание")
        ],
        [
            KeyboardButton(text="❌ Отменить действие")
        ]
    ],
    resize_keyboard=True
)


publish_confirm_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✅ Опубликовать")],
        [KeyboardButton(text="❌ Отменить действие")],
    ],
    resize_keyboard=True,
)


offline_sale_confirm_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✅ Да, убрать из каталога")],
        [KeyboardButton(text="❌ Отменить действие")],
    ],
    resize_keyboard=True,
)


unpublish_confirm_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✅ Да, снять с публикации")],
        [KeyboardButton(text="❌ Отменить действие")],
    ],
    resize_keyboard=True,
)
