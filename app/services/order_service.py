import asyncio
import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.keyboards.admin import active_chat_keyboard, take_client_keyboard
from app.services.assortment_service import get_product_by_id
from app.services.florist_service import (
    get_unnotified_requests,
    mark_request_notified,
)
from app.services.product_preview import create_product_caption
from app.services.profile_service_db import get_profile
from data.admins import get_florist_recipient_ids


logger = logging.getLogger(__name__)
MOSCOW_TZ = ZoneInfo("Europe/Moscow")
OPEN_HOUR = 9
CLOSE_HOUR = 21


def format_order_extras(raw_extras: str | dict | None) -> str:
    """Показывает флористу все ответы клиента по предложенным дополнениям."""
    if isinstance(raw_extras, str):
        try:
            extras = json.loads(raw_extras)
        except (TypeError, ValueError):
            extras = {}
    else:
        extras = raw_extras or {}
    balloons = {
        "gel": "Фольгированные",
        "latex": "латексные",
        "both": "Фольгированные и латексные",
        "no": "нет",
    }.get(extras.get("balloons"), "нет")
    return (
        "🎁 Предложение дополнений показано клиенту:\n"
        f"• открытка (1 шт.): {'да' if extras.get('card') else 'нет'}\n"
        f"• шарики: {balloons}\n"
        f"• упаковка: {'да' if extras.get('packaging') else 'нет'}\n"
        f"• доставка: {'да' if extras.get('delivery') else 'нет'}"
    )


def is_business_hours(now: datetime | None = None) -> bool:
    """Проверяет часы работы по Москве: с 09:00 включительно до 21:00."""
    current = now or datetime.now(MOSCOW_TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=MOSCOW_TZ)
    else:
        current = current.astimezone(MOSCOW_TZ)
    return OPEN_HOUR <= current.hour < CLOSE_HOUR


def _profile_text(user_id: int, profile: dict | None) -> str:
    """Формирует профиль клиента, не подставляя строку None в уведомление."""
    if not profile:
        return f"🆔 Telegram ID: {user_id}\nПрофиль не заполнен"
    return (
        f"👤 Имя: {profile.get('name') or 'не указано'}\n"
        f"📞 Телефон: {profile.get('phone') or 'не указан'}\n"
        f"🌹 Любимые цветы: {profile.get('favorite_flowers') or 'не указаны'}\n"
        f"🎂 День рождения: {profile.get('birthday') or 'не указан'}\n"
        f"🆔 Telegram ID: {user_id}"
    )


async def notify_florists_about_order(bot, request: dict) -> int:
    """Отправляет всем флористам профиль, заявку и карточку заказанного товара."""
    product = get_product_by_id(request["product_id"])
    if not product:
        logger.error("Для заказа #%s не найден товар", request["id"])
        return 0

    profile = get_profile(request["user_id"])
    card = create_product_caption(product, show_id=False)
    notification = (
        f"🛒 Новый заказ #{request['id']}\n\n"
        f"{_profile_text(request['user_id'], profile)}\n\n"
        "Клиент выбрал товар из ассортимента.\n\n"
        f"{format_order_extras(request.get('extras'))}"
    )
    # Если консультация уже была взята флористом, заказ продолжает тот же
    # диалог и отправляется только назначенному сотруднику. Для новой заявки
    # уведомляем всех доступных флористов, кроме самого клиента.
    if request.get("status") == "in_progress" and request.get("admin_id"):
        candidates = (request["admin_id"],)
        keyboard = active_chat_keyboard(request["id"])
    else:
        candidates = get_florist_recipient_ids(request["user_id"])
        keyboard = take_client_keyboard(request["id"])
    recipients = tuple(
        admin_id for admin_id in candidates if admin_id != request["user_id"]
    )

    notified = 0
    for admin_id in recipients:
        try:
            if product.get("photo"):
                await bot.send_photo(admin_id, product["photo"], caption=card)
            else:
                await bot.send_message(admin_id, card)
            await bot.send_message(
                admin_id,
                notification,
                reply_markup=keyboard,
            )
            notified += 1
        except Exception:
            # Недоступность одного администратора не блокирует остальных.
            logger.exception(
                "Не удалось уведомить флориста %s о заказе #%s",
                admin_id,
                request["id"],
            )
    if notified:
        mark_request_notified(request["id"])
    return notified


async def notify_florists_about_consultation(bot, request: dict) -> int:
    """Отправляет обращение с исходным Telegram-контентом и фиксирует доставку."""
    profile = get_profile(request["user_id"])
    if request.get("request_type") == "support":
        title = (
            f"⚠️ Проблема по доставленному заказу "
            f"#{request.get('related_request_id')}"
        )
    else:
        title = f"🆕 Новая заявка #{request['id']}"
    notification = (
        f"{title}\n"
        f"🆔 Заявка #{request['id']}\n\n"
        f"{_profile_text(request['user_id'], profile)}\n\n"
        "💬 Сообщение клиента приложено ниже."
    )
    notified = 0
    for admin_id in get_florist_recipient_ids(request["user_id"]):
        try:
            await bot.send_message(admin_id, notification)
            if request.get("source_chat_id") and request.get("source_message_id"):
                # copy_message сохраняет тип исходного контента: текст, фото,
                # видео, GIF, стикер, документ, голосовое, геолокацию и т.д.
                await bot.copy_message(
                    chat_id=admin_id,
                    from_chat_id=request["source_chat_id"],
                    message_id=request["source_message_id"],
                    reply_markup=take_client_keyboard(request["id"]),
                )
            else:
                await bot.send_message(
                    admin_id,
                    request.get("client_message") or "Содержание обращения не указано",
                    reply_markup=take_client_keyboard(request["id"]),
                )
            notified += 1
        except Exception:
            logger.exception(
                "Не удалось уведомить флориста %s о заявке #%s",
                admin_id,
                request["id"],
            )
    if notified:
        mark_request_notified(request["id"])
    return notified


async def notify_florists_about_request(bot, request: dict) -> int:
    """Выбирает формат уведомления для заказа или обычной консультации."""
    if request.get("request_type") == "order":
        return await notify_florists_about_order(bot, request)
    return await notify_florists_about_consultation(bot, request)


async def notify_pending_requests(bot) -> int:
    """Повторяет недоставленные уведомления независимо от времени суток."""
    delivered = 0
    for request in get_unnotified_requests():
        if await notify_florists_about_request(bot, request):
            delivered += 1
    return delivered


async def notify_pending_orders(bot) -> int:
    """Совместимое имя для старых вызовов общей очереди уведомлений."""
    return await notify_pending_requests(bot)


async def order_notification_loop(bot, interval_seconds: int = 60) -> None:
    """Регулярно повторяет все недоставленные заявки без ночной блокировки."""
    while True:
        try:
            await notify_pending_requests(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Ошибка фоновой доставки заказов")
        await asyncio.sleep(interval_seconds)
