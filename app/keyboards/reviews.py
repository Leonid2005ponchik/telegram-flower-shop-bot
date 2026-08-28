from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


SKIP_REVIEW_PHOTO = "⏭ Без фотографии"


def leave_review_keyboard(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⭐ Оставить отзыв",
                    callback_data=f"leave_review:{request_id}",
                )
            ]
        ]
    )


def delivered_followup_keyboard(request_id: int) -> InlineKeyboardMarkup:
    """После доставки предлагает отзыв или отдельное обращение по проблеме."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⭐ Оставить отзыв",
                    callback_data=f"leave_review:{request_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚠️ Проблема с доставкой",
                    callback_data=f"order_problem:{request_id}",
                )
            ],
        ]
    )


review_rating_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text=f"{rating} ⭐", callback_data=f"review_rating:{rating}")
            for rating in range(1, 6)
        ]
    ]
)


review_photo_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=SKIP_REVIEW_PHOTO)],
        [KeyboardButton(text="❌ Отменить")],
    ],
    resize_keyboard=True,
)


def review_moderation_keyboard(review_id: int, is_published: bool) -> InlineKeyboardMarkup:
    action = "review_hide" if is_published else "review_publish"
    text = "🙈 Скрыть отзыв" if is_published else "✅ Опубликовать отзыв"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=f"{action}:{review_id}")]
        ]
    )
