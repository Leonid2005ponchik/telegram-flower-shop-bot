from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


CANCEL_NEWS_TEXT = "❌ Отмена"


news_manage_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📢 Опубликовать")
        ],
        [
            KeyboardButton(text="✏️ Изменить новость")
        ],
        [
            KeyboardButton(
                text="🗑 Удалить новость"
            )
        ],
        [
            KeyboardButton(
                text="⬅️ Назад в админку"
            )
        ],
    ],
    resize_keyboard=True
)

# На шагах свободного ввода оставляем только отмену. Так кнопки выбора поля
# не могут случайно сохраниться как новый заголовок или текст новости.
cancel_news_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=CANCEL_NEWS_TEXT)]
    ],
    resize_keyboard=True
)

edit_news_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📰 Изменить заголовок")
        ],
        [
            KeyboardButton(text="📝 Изменить текст")
        ],
        [
            KeyboardButton(text="📷 Изменить фото")
        ],
        [
            KeyboardButton(text=CANCEL_NEWS_TEXT)
        ]
    ],
    resize_keyboard=True
)

skip_photo_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="⏭ Пропустить фото")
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
            KeyboardButton(text=CANCEL_NEWS_TEXT)
        ]
    ],
    resize_keyboard=True
)

publish_confirm_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="✅ Отправить")
        ],
        [
            KeyboardButton(text=CANCEL_NEWS_TEXT)
        ]
    ],
    resize_keyboard=True
)
