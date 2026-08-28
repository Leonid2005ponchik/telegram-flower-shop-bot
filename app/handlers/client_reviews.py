import logging

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.keyboards.reply import get_menu_for_user
from app.keyboards.reviews import (
    SKIP_REVIEW_PHOTO,
    review_photo_menu,
    review_rating_keyboard,
)
from app.services.florist_service import get_delivered_order_for_user
from app.services.review_service import get_public_reviews, review_exists, save_review
from app.state.review import ReviewStates
from app.validator.content import REVIEW_TEXT_MAX, validate_length


router = Router()
logger = logging.getLogger(__name__)


def _request_id(data: str) -> int | None:
    try:
        return int(data.rsplit(":", 1)[1])
    except (AttributeError, IndexError, TypeError, ValueError):
        return None


@router.message(StateFilter(None), F.text == "⭐ Отзывы клиентов")
async def show_public_reviews(message: Message):
    """Показывает хорошие отзывы без имени, user_id и других личных данных."""
    reviews = get_public_reviews()
    if reviews is None:
        await message.answer("❌ Не удалось загрузить отзывы.")
        return
    if not reviews:
        await message.answer("⭐ Опубликованных отзывов пока нет.")
        return
    for review in reviews:
        caption = f"{'⭐' * review['rating']}\n\n{review['text']}"
        if review.get("photo"):
            await message.answer_photo(review["photo"], caption=caption)
        else:
            await message.answer(caption)


@router.callback_query(StateFilter(None), F.data.startswith("leave_review:"))
async def start_review(callback: CallbackQuery, state: FSMContext):
    request_id = _request_id(callback.data)
    order = (
        get_delivered_order_for_user(request_id, callback.from_user.id)
        if request_id is not None
        else None
    )
    if not order:
        await callback.answer("Отзыв для этого заказа недоступен", show_alert=True)
        return
    if review_exists(request_id):
        await callback.answer("Вы уже оставили отзыв", show_alert=True)
        return
    await state.set_data({"review_request_id": request_id})
    await state.set_state(ReviewStates.rating)
    await callback.message.answer(
        "⭐ Оцените заказ от 1 до 5:", reply_markup=review_rating_keyboard
    )
    await callback.answer()


@router.callback_query(ReviewStates.rating, F.data.startswith("review_rating:"))
async def select_review_rating(callback: CallbackQuery, state: FSMContext):
    try:
        rating = int(callback.data.rsplit(":", 1)[1])
    except (TypeError, ValueError):
        rating = 0
    if rating not in range(1, 6):
        await callback.answer("Некорректная оценка", show_alert=True)
        return
    await state.update_data(review_rating=rating)
    await state.set_state(ReviewStates.text)
    await callback.message.answer("✍️ Напишите текст отзыва:")
    await callback.answer()


@router.message(ReviewStates.text, F.text)
async def get_review_text(message: Message, state: FSMContext):
    valid, review_text = validate_length(message.text, REVIEW_TEXT_MAX, "Отзыв")
    if not valid:
        await message.answer(review_text)
        return
    await state.update_data(review_text=review_text)
    await state.set_state(ReviewStates.photo)
    await message.answer(
        "📸 Пришлите фотографию букета без людей и личной информации "
        "или нажмите «Без фотографии».",
        reply_markup=review_photo_menu,
    )


async def _finish_review(message: Message, state: FSMContext, photo: str | None) -> None:
    data = await state.get_data()
    saved = save_review(
        user_id=message.from_user.id,
        request_id=data["review_request_id"],
        rating=data["review_rating"],
        text=data["review_text"],
        photo=photo,
    )
    if not saved:
        await message.answer("❌ Не удалось сохранить отзыв. Возможно, он уже отправлен.")
        return
    await state.clear()
    if data["review_rating"] >= 4:
        visibility = (
            "Положительный отзыв появился в обезличенном клиентском разделе — "
            "фотография для публикации не обязательна."
        )
    else:
        visibility = "Отзыв сохранён и доступен администраторам для работы."
    await message.answer(
        f"✅ Спасибо за отзыв! {visibility}",
        reply_markup=get_menu_for_user(message.from_user.id),
    )


@router.message(ReviewStates.photo, F.photo)
async def get_review_photo(message: Message, state: FSMContext):
    await _finish_review(message, state, message.photo[-1].file_id)


@router.message(ReviewStates.photo, F.text == SKIP_REVIEW_PHOTO)
async def skip_review_photo(message: Message, state: FSMContext):
    await _finish_review(message, state, None)


@router.message(ReviewStates.rating)
async def review_rating_requires_button(message: Message):
    await message.answer("⭐ Выберите оценку кнопкой от 1 до 5.")


@router.message(ReviewStates.text)
async def review_text_required(message: Message):
    await message.answer("✍️ Напишите отзыв текстовым сообщением.")


@router.message(ReviewStates.photo)
async def review_photo_required(message: Message):
    await message.answer("📸 Отправьте фотографию или нажмите «Без фотографии».")
