import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, Message

from app.filters.admin import IsAdmin
from app.keyboards.admin import (
    CANCEL_ADMIN_REPLY_TEXT,
    FINISH_DIALOG_TEXT,
    active_chat_keyboard,
    cancel_admin_reply,
    client_dialog_menu,
)
from app.keyboards.assortment import order_dialog_menu
from app.keyboards.reply import get_menu_for_user
from app.services.florist_service import (
    assign_request,
    close_request,
    get_request_by_id,
    mark_order_delivered,
)
from app.keyboards.reviews import delivered_followup_keyboard
from app.config import SHOP_NAME
from app.state.admin import AdminStates
from data.admins import is_admin


router = Router()
logger = logging.getLogger(__name__)

# Фильтруем оба типа административных событий на уровне роутера. Callback-кнопку
# нельзя активировать обычному пользователю даже при пересланном сообщении.
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


def _request_id(callback_data: str) -> int | None:
    """Безопасно извлекает числовой ID из callback_data вида ``action:123``."""
    try:
        return int(callback_data.rsplit(":", 1)[1])
    except (IndexError, TypeError, ValueError):
        return None


async def _set_answer_mode(state: FSMContext, request: dict) -> None:
    """Сохраняет конкретную заявку, которой флорист сейчас отвечает."""
    await state.set_state(AdminStates.waiting_answer)
    await state.set_data(
        {
            "request_id": request["id"],
            "client_id": request["user_id"],
        }
    )


@router.callback_query(
    StateFilter(None, AdminStates.waiting_answer),
    F.data.startswith("take_request:")
)
async def take_request(callback: CallbackQuery, state: FSMContext):
    """Атомарно закрепляет одну заявку за нажавшим кнопку флористом."""
    admin_id = callback.from_user.id
    if not is_admin(admin_id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    request_id = _request_id(callback.data)
    if request_id is None:
        await callback.answer("❌ Некорректная заявка", show_alert=True)
        return

    # Сервис обновит строку только при status='new', поэтому два флориста
    # не смогут одновременно получить одну и ту же заявку.
    request = assign_request(request_id, admin_id)
    if not request:
        await callback.answer(
            "⚠️ Заявку уже взял другой флорист или она закрыта",
            show_alert=True
        )
        return

    await _set_answer_mode(state, request)
    await callback.message.answer(
        f"✅ Заявка #{request_id} закреплена за Вами.\n\n"
        "Напишите сообщение клиенту:",
        reply_markup=cancel_admin_reply
    )
    try:
        await callback.message.edit_reply_markup(
            reply_markup=active_chat_keyboard(request_id)
        )
    except Exception:
        # Заявка уже назначена; ошибка обновления старого сообщения не должна
        # отменять успешное взятие клиента в работу.
        logger.exception("Не удалось обновить кнопки заявки #%s", request_id)

    try:
        if request.get("request_type") == "order":
            client_text = (
                "🌿 Флорист подключился к заказу. Обсудите детали, затем нажмите "
                "«✅ Подтвердить покупку» или «❌ Отменить заказ»."
            )
        else:
            client_text = (
                "🌿 Флорист подключился к диалогу. Можете продолжать переписку."
            )
        await callback.bot.send_message(
            request["user_id"],
            client_text,
            reply_markup=(
                order_dialog_menu
                if request.get("request_type") == "order"
                else client_dialog_menu
            ),
        )
    except Exception:
        logger.exception(
            "Не удалось уведомить клиента о назначении заявки #%s",
            request_id
        )
    await callback.answer()


@router.callback_query(
    StateFilter(None, AdminStates.waiting_answer),
    F.data.startswith("reply_request:")
)
async def reply_to_request(callback: CallbackQuery, state: FSMContext):
    """Восстанавливает режим ответа из кнопки под сообщением клиента."""
    admin_id = callback.from_user.id
    request_id = _request_id(callback.data)
    request = get_request_by_id(request_id) if request_id is not None else None

    if (
        not is_admin(admin_id)
        or not request
        or request["status"] != "in_progress"
        or request["admin_id"] != admin_id
    ):
        await callback.answer("⚠️ Этот диалог вам недоступен", show_alert=True)
        return

    await _set_answer_mode(state, request)
    await callback.message.answer(
        f"✍️ Ответ для клиента по заявке #{request_id}:",
        reply_markup=cancel_admin_reply
    )
    await callback.answer()


async def _notify_closed(bot, request: dict) -> None:
    """Уведомляет клиента; сбой Telegram не возвращает закрытую заявку в работу."""
    try:
        if request.get("request_type") == "order":
            text = (
                "❌ Флорист завершил заказ без покупки. Диалог закрыт, "
                "а товар снова доступен в ассортименте."
            )
        else:
            text = (
                "✅ Диалог с флористом завершён.\n\n"
                "Если появится новый вопрос, снова нажмите «🌸 Позвать флориста»."
            )
        await bot.send_message(request["user_id"], text)
    except Exception:
        logger.exception(
            "Не удалось уведомить клиента о закрытии заявки #%s",
            request["id"]
        )


@router.callback_query(
    StateFilter(None, AdminStates.waiting_answer),
    F.data.startswith("close_request:")
)
async def close_request_callback(callback: CallbackQuery, state: FSMContext):
    """Закрывает диалог по inline-кнопке только для назначенного флориста."""
    admin_id = callback.from_user.id
    if not is_admin(admin_id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    request_id = _request_id(callback.data)
    current = get_request_by_id(request_id) if request_id is not None else None
    if current and current.get("resolution") == "purchased":
        await callback.answer(
            "Покупка подтверждена. Закройте заказ кнопкой «Цветы доставлены».",
            show_alert=True,
        )
        return
    request = close_request(request_id, admin_id) if request_id is not None else None
    if not request:
        await callback.answer(
            "⚠️ Диалог уже закрыт или закреплён за другим флористом",
            show_alert=True
        )
        return

    data = await state.get_data()
    if data.get("request_id") == request_id:
        await state.clear()

    await _notify_closed(callback.bot, request)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        logger.exception("Не удалось убрать кнопки закрытой заявки #%s", request_id)
    await callback.message.answer(
        f"✅ Диалог по заявке #{request_id} завершён.",
        reply_markup=get_menu_for_user(admin_id)
    )
    await callback.answer()


@router.callback_query(
    StateFilter(None, AdminStates.waiting_answer),
    F.data.startswith("mark_delivered:"),
)
async def mark_delivered_callback(callback: CallbackQuery, state: FSMContext):
    """Фиксирует доставку и только после неё приглашает клиента к отзыву."""
    request_id = _request_id(callback.data)
    request = (
        mark_order_delivered(request_id, callback.from_user.id)
        if request_id is not None
        else None
    )
    if not request:
        await callback.answer(
            "Доставка уже отмечена или заказ вам недоступен", show_alert=True
        )
        return

    try:
        await callback.bot.send_message(
            request["user_id"],
            f"💐 Заказ #{request['id']} доставлен.\n\n"
            "Надеемся, цветы вас порадовали! Оставьте, пожалуйста, отзыв. "
            "Можно добавить фотографию букета без людей и личной информации.",
            reply_markup=delivered_followup_keyboard(request["id"]),
        )
    except Exception:
        logger.exception("Не удалось запросить отзыв по заказу #%s", request["id"])
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        logger.exception("Не удалось убрать кнопку доставки заказа #%s", request["id"])
    await callback.message.answer(f"✅ Доставка заказа #{request['id']} отмечена.")
    await callback.answer()


@router.message(AdminStates.waiting_answer, F.text == FINISH_DIALOG_TEXT)
async def finish_admin_dialog(message: Message, state: FSMContext):
    """Закрывает текущий диалог из клавиатуры режима ответа."""
    data = await state.get_data()
    request_id = data.get("request_id")
    request = close_request(request_id, message.from_user.id) if request_id else None

    if not request:
        await state.clear()
        await message.answer(
            "⚠️ Активный диалог не найден.",
            reply_markup=get_menu_for_user(message.from_user.id)
        )
        return

    await _notify_closed(message.bot, request)
    await state.clear()
    await message.answer(
        f"✅ Диалог по заявке #{request_id} завершён.",
        reply_markup=get_menu_for_user(message.from_user.id)
    )


@router.message(AdminStates.waiting_answer, F.text == CANCEL_ADMIN_REPLY_TEXT)
async def cancel_admin_answer(message: Message, state: FSMContext):
    """Выходит из режима набора ответа, но не закрывает сам диалог."""
    await state.clear()
    await message.answer(
        "❌ Ответ отменён. Диалог остаётся активным.",
        reply_markup=get_menu_for_user(message.from_user.id)
    )


@router.message(AdminStates.waiting_answer)
async def send_answer(message: Message, state: FSMContext):
    """Копирует клиенту любой Telegram-контент назначенного флориста."""
    data = await state.get_data()
    request_id = data.get("request_id")
    request = get_request_by_id(request_id) if request_id else None

    if (
        not request
        or request["status"] != "in_progress"
        or request["admin_id"] != message.from_user.id
    ):
        await state.clear()
        await message.answer(
            "❌ Активная заявка не найдена или назначена другому флористу.",
            reply_markup=get_menu_for_user(message.from_user.id)
        )
        return

    try:
        await message.bot.send_message(
            request["user_id"],
            f"🌼 {SHOP_NAME}\n\nОтвет флориста по заявке #{request['id']}:",
        )
        await message.bot.copy_message(
            chat_id=request["user_id"],
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )
    except Exception:
        logger.exception("Не удалось отправить ответ по заявке #%s", request["id"])
        await message.answer("❌ Не удалось отправить сообщение клиенту.")
        return
    # Состояние не очищаем: флорист может отправить несколько сообщений подряд
    # или завершить диалог отдельной кнопкой.
    await message.answer(
        "✅ Сообщение отправлено. Можете написать ещё или завершить диалог.",
        reply_markup=cancel_admin_reply
    )
