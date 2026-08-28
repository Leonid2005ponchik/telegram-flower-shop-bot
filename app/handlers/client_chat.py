import logging

from aiogram import Router
from aiogram.types import Message

from app.keyboards.admin import active_chat_keyboard, take_client_keyboard
from app.services.florist_service import get_request_by_user
from data.admins import get_florist_recipient_ids


router = Router()
logger = logging.getLogger(__name__)


@router.message()
async def client_message(message: Message):
    """Копирует назначенному флористу любой Telegram-контент клиента."""
    request = get_request_by_user(message.from_user.id)
    if not request:
        return

    # Не запрещаем клиентскую переписку только из-за наличия admin-прав:
    # владелец бота может безопасно проверять путь клиента со своего аккаунта.

    # ID заявки в кнопках позволяет флористу восстановить нужный диалог
    # даже после перезапуска бота или выхода из FSM-состояния ответа.
    if request.get("admin_id") and request["admin_id"] != message.from_user.id:
        recipients = (request["admin_id"],)
        keyboard = active_chat_keyboard(request["id"])
    elif request.get("status") == "new":
        # Пока заявку не взяли, дополнительные вложения получают все флористы.
        recipients = get_florist_recipient_ids(message.from_user.id)
        keyboard = take_client_keyboard(request["id"])
    else:
        return

    for recipient_id in recipients:
        try:
            await message.bot.send_message(
                recipient_id,
                "💬 Новое сообщение клиента\n\n"
                f"👤 {message.from_user.full_name}\n"
                f"🆔 Заявка #{request['id']}",
            )
            await message.bot.copy_message(
                chat_id=recipient_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
                reply_markup=keyboard,
            )
        except Exception:
            logger.exception(
                "Не удалось переслать сообщение клиента по заявке #%s",
                request["id"],
            )
            await message.answer(
                "❌ Не удалось передать сообщение флористу. Попробуйте ещё раз."
            )
            return
