import logging

from aiogram import Router, F # роуты и быстрое сообщение 
from aiogram.types import Message # само сообщение клиента 
from aiogram.fsm.context import FSMContext # состояния 
from aiogram.filters import StateFilter

from app.config import SHOP_NAME
from app.state.florist import FloristStates # состояние 
from app.keyboards.admin import (
    CANCEL_CLIENT_REQUEST_TEXT,
    FINISH_CLIENT_DIALOG_TEXT,
    cancel_client_request_menu,
    client_dialog_menu,
)
from app.keyboards.reply import get_menu_for_user
from app.services.profile_service_db import get_profile
from app.services.florist_service import (
    close_dialog_by_user,
    create_support_request,
    create_request,
    get_request_by_id,
    get_request_by_user,
)
from data.admins import get_florist_recipient_ids
from app.services.order_service import (
    is_business_hours,
    notify_florists_about_request,
)


router = Router()
logger = logging.getLogger(__name__)


def _message_summary(message: Message) -> str:
    """Текст для БД; исходный контент отдельно сохраняется по Telegram ID."""
    return (
        message.text
        or message.caption
        or f"Вложение Telegram: {message.content_type}"
    )


@router.message(StateFilter(None), F.text == "🌸 Позвать флориста")  # кнопка позвать флориста
async def call_florist(
    message: Message,
    state: FSMContext
):

    # Не запускаем повторную форму, пока предыдущая заявка ожидает флориста
    # или по ней уже идёт диалог.
    existing_request = get_request_by_user(message.from_user.id)
    if existing_request:
        if existing_request["status"] == "new":
            status_text = "уже передана флористам и ожидает ответа"
        else:
            status_text = "уже находится в работе — продолжайте писать в этот чат"

        await message.answer(
            f"🌿 Ваша заявка #{existing_request['id']} {status_text}.",
            reply_markup=client_dialog_menu,
        )
        return

    profile = get_profile(
        message.from_user.id
    )

    # просим через await написать свой вопрос 
    if profile:

        await message.answer(
            "🌿🌸 Напишите, какой букет или помощь вам нужны.\n"
            "Можно отправить текст, фото, видео, GIF, стикер, документ, "
            "голосовое или геолокацию 💐",
            reply_markup=cancel_client_request_menu,
        )

    else:

        await message.answer(
            f"🌼 {SHOP_NAME}\n\n"
            "Спасибо, что обратились к нам 🌿\n\n"
            "Расскажите, какой букет или помощь вам нужна — "
            "наш флорист обязательно поможет подобрать подходящий вариант 💐\n\n"
            "Если вы заполните профиль, мы сможем лучше учитывать ваши пожелания "
            "и любимые цветы 🌸\n\n"
            "Можно отправлять текст и любые вложения Telegram.",
            reply_markup=cancel_client_request_menu,
        )


    await state.set_state(
        FloristStates.waiting_message
    )


@router.message(
    StateFilter(FloristStates.waiting_message, FloristStates.waiting_support_message),
    F.text == CANCEL_CLIENT_REQUEST_TEXT,
)
async def cancel_florist_message(message: Message, state: FSMContext):
    """Отменяет форму до создания заявки и ничего не отправляет флористам."""
    await state.clear()
    await message.answer(
        "❌ Обращение отменено.",
        reply_markup=get_menu_for_user(message.from_user.id),
    )


@router.message(
    StateFilter(FloristStates.waiting_message, FloristStates.waiting_support_message)
)
async def get_florist_message(
    message: Message,
    state: FSMContext
):

    data = await state.get_data()
    current_state = await state.get_state()
    summary = _message_summary(message)
    if current_state == FloristStates.waiting_support_message.state:
        request = create_support_request(
            message.from_user.id,
            data.get("support_order_id"),
            summary,
            message.chat.id,
            message.message_id,
        )
        request_id = request["id"] if request else None
    else:
        # Сначала сохраняем заявку и ссылку на исходное сообщение. copy_message
        # затем передаст флористу любой поддерживаемый Telegram-контент.
        request_id = create_request(
            message.from_user.id,
            summary,
            message.chat.id,
            message.message_id,
        )
        request = get_request_by_id(request_id) if request_id else None

    if request_id is None or request is None:
        existing_request = get_request_by_user(message.from_user.id)
        await state.clear()
        if existing_request:
            await message.answer(
                f"🌿 У вас уже есть незавершённая заявка "
                f"#{existing_request['id']}."
            )
        else:
            await message.answer(
                "❌ Не удалось создать заявку. Пожалуйста, попробуйте позже."
            )
        return

    notified_admins = await notify_florists_about_request(message.bot, request)

    if notified_admins:
        delivery_text = "Мы получили ваш вопрос и сразу передали его флористам."
    else:
        delivery_text = (
            "Мы сохранили ваш вопрос и продолжим автоматически отправлять его "
            "флористам."
        )
    if not is_business_hours():
        delivery_text += " Сейчас позднее время, поэтому ответ может прийти после 09:00."
    await message.answer(
        f"🌼 {SHOP_NAME}\n\n"
        "Спасибо за обращение 🌿\n\n"
        f"{delivery_text}\n"
        "Уведомление отправляется независимо от времени суток 💐",
        reply_markup=client_dialog_menu,
    )

    await state.clear()


async def _notify_dialog_closed(bot, request: dict) -> None:
    if request.get("admin_id"):
        recipients = (request["admin_id"],)
    else:
        recipients = get_florist_recipient_ids(request["user_id"])
    for admin_id in recipients:
        try:
            await bot.send_message(
                admin_id,
                f"❌ Клиент закрыл заявку #{request['id']}.",
            )
        except Exception:
            logger.exception(
                "Не удалось уведомить флориста %s о закрытии заявки #%s",
                admin_id,
                request["id"],
            )


async def _close_client_dialog(
    message: Message,
    state: FSMContext,
    cancelled: bool,
) -> None:
    request = close_dialog_by_user(message.from_user.id, cancelled=cancelled)
    if not request:
        await message.answer(
            "⚠️ Активное обращение к флористу не найдено.",
            reply_markup=get_menu_for_user(message.from_user.id),
        )
        return
    await _notify_dialog_closed(message.bot, request)
    await state.clear()
    action = "отменено" if cancelled else "завершено"
    await message.answer(
        f"✅ Обращение #{request['id']} {action}.",
        reply_markup=get_menu_for_user(message.from_user.id),
    )


@router.message(StateFilter(None), F.text == CANCEL_CLIENT_REQUEST_TEXT)
async def cancel_client_dialog(message: Message, state: FSMContext):
    """Отменяет ожидающую или активную консультацию пользователя."""
    await _close_client_dialog(message, state, cancelled=True)


@router.message(StateFilter(None), F.text == FINISH_CLIENT_DIALOG_TEXT)
async def finish_client_dialog(message: Message, state: FSMContext):
    """Завершает консультацию по инициативе клиента."""
    await _close_client_dialog(message, state, cancelled=False)
