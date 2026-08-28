import json
import logging

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.keyboards.assortment import (
    CANCEL_ORDER_TEXT,
    CONFIRM_ORDER_TEXT,
    PROVIDE_ADDRESS_IN_CHAT_TEXT,
    assortment_menu,
    delivery_details_menu,
    order_dialog_menu,
    preorder_keyboard,
    product_order_keyboard,
    addon_yes_no_keyboard,
    addon_balloons_keyboard,
)
from app.keyboards.reply import get_menu_for_user
from app.keyboards.admin import (
    cancel_client_request_menu,
    delivered_order_keyboard,
)
from app.services.assortment_service import get_product_by_id, get_published_products
from app.services.florist_service import (
    cancel_order_by_user,
    confirm_order_by_user,
    create_order_request,
    get_delivered_order_for_user,
    get_request_by_user,
    get_order_history,
    save_order_delivery_details,
)
from app.services.order_service import (
    format_order_extras,
    is_business_hours,
    notify_florists_about_order,
)
from app.services.product_preview import create_product_caption
from app.state.assortment import ClientAssortmentStates
from app.state.florist import FloristStates


router = Router()
logger = logging.getLogger(__name__)

CATEGORY_MAP = {
    "🌹 Букеты": "bouquets",
    "🌿 Композиции": "compositions",
    "🎈 Воздушные шары": "balloons",
}


@router.message(StateFilter(None), F.text == "💐 Ассортимент")
async def open_assortment(message: Message, state: FSMContext):
    """Открывает реальные категории опубликованного каталога."""
    active = get_request_by_user(message.from_user.id)
    if active and active.get("request_type") == "order":
        if active.get("resolution") == "purchased":
            await message.answer(
                f"✅ Покупка по заказу #{active['id']} подтверждена и ожидает "
                "доставки. Чат с флористом остаётся открыт.",
                reply_markup=get_menu_for_user(message.from_user.id),
            )
            return
        await message.answer(
            f"🛒 У вас уже есть активный заказ #{active['id']}.\n"
            "Завершите или отмените его перед выбором другого товара.",
            reply_markup=order_dialog_menu,
        )
        return
    await message.answer("💐 Выберите категорию:", reply_markup=assortment_menu)
    await state.set_state(ClientAssortmentStates.category)


@router.message(
    StateFilter(ClientAssortmentStates.category, ClientAssortmentStates.viewing),
    F.text.in_(CATEGORY_MAP.keys()),
)
async def show_category(message: Message, state: FSMContext):
    """Показывает только свободные опубликованные товары выбранной категории."""
    products = get_published_products(CATEGORY_MAP[message.text])
    if not products:
        await message.answer(
            "🌿 В этой категории сейчас нет свободных товаров. Выберите другую."
        )
        return

    for product in products:
        caption = create_product_caption(product, show_id=False)
        keyboard = product_order_keyboard(product["id"])
        if product.get("photo"):
            await message.answer_photo(
                product["photo"], caption=caption, reply_markup=keyboard
            )
        else:
            await message.answer(caption, reply_markup=keyboard)
    await state.set_state(ClientAssortmentStates.viewing)


@router.message(
    StateFilter(None, ClientAssortmentStates.category, ClientAssortmentStates.viewing),
    F.text == "📜 История заказов",
)
async def show_order_history(message: Message, state: FSMContext):
    """Показывает клиенту только его подтверждённые покупки."""
    orders = get_order_history(message.from_user.id)
    if orders is None:
        await message.answer("❌ Не удалось загрузить историю заказов.")
        return
    if not orders:
        await message.answer("📜 В истории пока нет завершённых покупок.")
        return

    for order in orders:
        product = {
            "title": order["title"],
            "composition": order["composition"],
            "description": order["description"],
            "price": order["price"],
        }
        delivery = "доставлен" if order.get("delivered_at") else "ожидает доставки"
        caption = (
            f"📜 Заказ #{order['request_id']}\n"
            f"📦 Статус: {delivery}\n\n"
            f"{create_product_caption(product, show_id=False)}\n\n"
            f"{format_order_extras(order.get('extras'))}"
        )
        if order.get("photo"):
            await message.answer_photo(order["photo"], caption=caption)
        else:
            await message.answer(caption)
    await state.set_state(ClientAssortmentStates.category)


@router.callback_query(
    StateFilter(None, ClientAssortmentStates.category, ClientAssortmentStates.viewing),
    F.data == "assortment_back",
)
async def back_to_categories(callback: CallbackQuery, state: FSMContext):
    """Возвращает из карточки товара к выбору категории каталога."""
    await state.set_state(ClientAssortmentStates.category)
    await callback.message.answer("💐 Выберите категорию:", reply_markup=assortment_menu)
    await callback.answer()


def _callback_product_id(data: str) -> int | None:
    try:
        return int(data.rsplit(":", 1)[1])
    except (AttributeError, IndexError, TypeError, ValueError):
        return None


@router.callback_query(
    StateFilter(None, ClientAssortmentStates.category, ClientAssortmentStates.viewing),
    F.data.startswith("order_product:"),
)
async def order_product(callback: CallbackQuery, state: FSMContext):
    """Начинает выбор дополнений перед атомарным резервированием товара."""
    product_id = _callback_product_id(callback.data)
    if product_id is None:
        await callback.answer("Некорректный товар", show_alert=True)
        return

    product = get_product_by_id(product_id)
    if not product or product.get("status") != "published":
        await callback.answer(
            "Этот товар уже недоступен. Обновите ассортимент.",
            show_alert=True,
        )
        return

    active = get_request_by_user(callback.from_user.id)
    if active and active.get("request_type") == "order":
        await callback.answer(
            f"У вас уже есть активный заказ #{active['id']}.",
            show_alert=True,
        )
        return

    # До финального ответа товар ещё не резервируется. При завершении формы
    # сервис повторно проверит status='published' одной транзакцией.
    await state.set_data({"order_product_id": product_id, "extras": {}})
    await state.set_state(ClientAssortmentStates.addon_card)
    await callback.message.answer(
        "🎁 Хотите добавить открытку? Доступна 1 открытка.",
        reply_markup=addon_yes_no_keyboard("addon_card"),
    )
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        logger.exception("Не удалось убрать кнопку у товара #%s", product_id)
    await callback.answer()


async def _remove_inline_keyboard(callback: CallbackQuery) -> None:
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        logger.exception("Не удалось убрать клавиатуру шага дополнений")


@router.callback_query(
    ClientAssortmentStates.addon_card,
    F.data.in_({"addon_card:yes", "addon_card:no"}),
)
async def select_addon_card(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    extras = data.get("extras", {})
    extras["card"] = callback.data.endswith(":yes")
    await state.update_data(extras=extras)
    await state.set_state(ClientAssortmentStates.addon_balloons)
    await _remove_inline_keyboard(callback)
    await callback.message.answer(
        "🎈 Хотите дозаказать шарики? Выберите вариант:",
        reply_markup=addon_balloons_keyboard,
    )
    await callback.answer()


@router.callback_query(
    ClientAssortmentStates.addon_balloons,
    F.data.in_(
        {
            "addon_balloons:gel",
            "addon_balloons:latex",
            "addon_balloons:both",
            "addon_balloons:no",
        }
    ),
)
async def select_addon_balloons(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    extras = data.get("extras", {})
    extras["balloons"] = callback.data.rsplit(":", 1)[1]
    await state.update_data(extras=extras)
    await state.set_state(ClientAssortmentStates.addon_packaging)
    await _remove_inline_keyboard(callback)
    await callback.message.answer(
        "🎀 Нужна дополнительная упаковка?",
        reply_markup=addon_yes_no_keyboard("addon_packaging"),
    )
    await callback.answer()


@router.callback_query(
    ClientAssortmentStates.addon_packaging,
    F.data.in_({"addon_packaging:yes", "addon_packaging:no"}),
)
async def select_addon_packaging(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    extras = data.get("extras", {})
    extras["packaging"] = callback.data.endswith(":yes")
    await state.update_data(extras=extras)
    await state.set_state(ClientAssortmentStates.addon_delivery)
    await _remove_inline_keyboard(callback)
    await callback.message.answer(
        "🚚 Нужна доставка заказа?",
        reply_markup=addon_yes_no_keyboard("addon_delivery"),
    )
    await callback.answer()


@router.callback_query(
    ClientAssortmentStates.addon_delivery,
    F.data.in_({"addon_delivery:yes", "addon_delivery:no"}),
)
async def select_addon_delivery(callback: CallbackQuery, state: FSMContext):
    """Показывает итог выбора, но не резервирует товар без явного предзаказа."""
    data = await state.get_data()
    extras = data.get("extras", {})
    extras["delivery"] = callback.data.endswith(":yes")
    product_id = data.get("order_product_id")
    product = get_product_by_id(product_id)
    await state.update_data(extras=extras)
    await state.set_state(ClientAssortmentStates.preorder_confirmation)
    await _remove_inline_keyboard(callback)
    if not product or product.get("status") != "published":
        await state.clear()
        await callback.message.answer(
            "❌ Товар уже недоступен. Вернитесь в ассортимент.",
            reply_markup=get_menu_for_user(callback.from_user.id),
        )
        await callback.answer()
        return

    summary = (
        f"{create_product_caption(product, show_id=False)}\n\n"
        f"{format_order_extras(extras)}\n\n"
        "Проверьте данные и нажмите «📝 Сделать предзаказ»."
    )
    if product.get("photo"):
        await callback.message.answer_photo(
            product["photo"],
            caption=summary,
            reply_markup=preorder_keyboard,
        )
    else:
        await callback.message.answer(summary, reply_markup=preorder_keyboard)
    await callback.answer()


@router.callback_query(
    ClientAssortmentStates.preorder_confirmation,
    F.data == "cancel_preorder",
)
async def cancel_preorder(callback: CallbackQuery, state: FSMContext):
    """Отменяет ещё не созданный предзаказ без изменения товара в БД."""
    await state.clear()
    await _remove_inline_keyboard(callback)
    await callback.message.answer(
        "❌ Предзаказ отменён. Товар остался доступен в ассортименте.",
        reply_markup=get_menu_for_user(callback.from_user.id),
    )
    await callback.answer()


@router.callback_query(
    ClientAssortmentStates.preorder_confirmation,
    F.data == "make_preorder",
)
async def make_preorder(callback: CallbackQuery, state: FSMContext):
    """Только здесь атомарно резервирует товар и создаёт заявку флористу."""
    data = await state.get_data()
    extras = data.get("extras", {})
    product_id = data.get("order_product_id")
    request = create_order_request(callback.from_user.id, product_id, extras)
    if not request:
        active = get_request_by_user(callback.from_user.id)
        product = get_product_by_id(product_id)
        await state.clear()
        await _remove_inline_keyboard(callback)
        if active and active.get("request_type") == "order":
            text = (
                f"⚠️ У вас уже есть активный заказ #{active['id']}. "
                "Сначала завершите или отмените его."
            )
        elif not product or product.get("status") != "published":
            text = (
                "❌ Пока вы выбирали дополнения, товар заказал другой клиент "
                "или флорист снял его с публикации."
            )
        else:
            text = "❌ Не удалось сохранить заказ из-за ошибки базы данных. Попробуйте ещё раз."
        await callback.message.answer(
            text,
            reply_markup=get_menu_for_user(callback.from_user.id),
        )
        await callback.answer()
        return

    daytime = is_business_hours()
    # Уведомление всегда отправляется сразу. Часы работы влияют только на текст
    # предупреждения клиенту, но не задерживают Telegram-сообщение флористу.
    notified = await notify_florists_about_order(callback.bot, request)
    await state.clear()
    await _remove_inline_keyboard(callback)
    if request.get("status") == "in_progress" and notified:
        text = (
            f"✅ Товар зарезервирован в заявке #{request['id']}.\n"
            "Карточка товара и дополнения отправлены вашему флористу."
        )
    elif notified and daytime:
        text = (
            f"✅ Товар зарезервирован. Заказ #{request['id']} передан флористам.\n"
            "Ваши ответы по дополнениям также переданы флористу."
        )
    elif notified:
        text = (
            f"✅ Товар зарезервирован. Заказ #{request['id']} уже отправлен флористам.\n"
            "Сейчас позднее время, поэтому флорист может ответить после 09:00."
        )
    else:
        text = (
            f"✅ Товар зарезервирован. Заказ #{request['id']} сохранён.\n"
            "Первая отправка не удалась, но бот продолжит уведомлять флористов "
            "независимо от времени суток."
        )
    await callback.message.answer(text, reply_markup=order_dialog_menu)
    await callback.answer()


@router.message(F.text == CANCEL_ORDER_TEXT)
async def cancel_order(message: Message, state: FSMContext):
    """Отменяет заказ и сразу возвращает зарезервированный товар в каталог."""
    request = cancel_order_by_user(message.from_user.id)
    if not request:
        await message.answer(
            "⚠️ Активный заказ не найден.",
            reply_markup=get_menu_for_user(message.from_user.id),
        )
        return

    if request.get("admin_id"):
        try:
            await message.bot.send_message(
                request["admin_id"],
                f"❌ Клиент отменил заказ #{request['id']}.\n"
                "Диалог закрыт, товар возвращён в ассортимент.",
            )
        except Exception:
            logger.exception("Не удалось уведомить флориста об отмене #%s", request["id"])
    await state.clear()
    await message.answer(
        "❌ Заказ отменён. Диалог с флористом закрыт, товар снова доступен.",
        reply_markup=get_menu_for_user(message.from_user.id),
    )


@router.message(F.text == CONFIRM_ORDER_TEXT)
async def confirm_order(message: Message, state: FSMContext):
    """Запрашивает адрес для доставки либо сразу подтверждает самовывоз."""
    active = get_request_by_user(message.from_user.id)
    if not active or active.get("request_type") != "order":
        await message.answer("⚠️ Активный заказ не найден.")
        return
    if active["status"] != "in_progress":
        await message.answer(
            "🌿 Сначала дождитесь подключения флориста и согласуйте детали заказа."
        )
        return

    if active.get("resolution") == "purchased":
        await message.answer(
            "✅ Покупка уже подтверждена. Чат с флористом открыт до доставки."
        )
        return

    try:
        extras = json.loads(active.get("extras") or "{}")
    except (TypeError, ValueError):
        extras = {}
    if extras.get("delivery"):
        await state.set_data({"delivery_request_id": active["id"]})
        await state.set_state(ClientAssortmentStates.delivery_details)
        await message.answer(
            "🚚 Оставьте адрес доставки и актуальную информацию: подъезд, этаж, "
            "домофон, имя и телефон получателя. Можно отправить текст, контакт "
            "или геолокацию.\n\n"
            "Если хотите согласовать адрес лично, нажмите «Сообщить адрес "
            "флористу в чате».",
            reply_markup=delivery_details_menu,
        )
        return

    await _finish_purchase(message, state, active)


async def _finish_purchase(
    message: Message,
    state: FSMContext,
    active: dict,
) -> None:
    """Продаёт зарезервированный товар, сохраняя чат до доставки."""

    product = get_product_by_id(active["product_id"])
    request = confirm_order_by_user(message.from_user.id)
    if not request or not product:
        await message.answer("❌ Не удалось подтвердить покупку. Попробуйте ещё раз.")
        return

    summary = create_product_caption(product, show_id=False)
    florist_text = (
        f"✅ Клиент подтвердил покупку по заказу #{request['id']}.\n\n{summary}"
    )
    if request.get("delivery_details"):
        florist_text += f"\n\n🚚 Данные доставки:\n{request['delivery_details']}"
    try:
        await message.bot.send_message(
            request["admin_id"],
            florist_text + "\n\nПосле вручения нажмите «📦 Цветы доставлены».",
            reply_markup=delivered_order_keyboard(request["id"]),
        )
    except Exception:
        logger.exception("Не удалось отправить итог флористу заявки #%s", request["id"])
    await state.clear()
    await message.answer(
        f"✅ Покупка подтверждена. Заказ #{request['id']} ожидает доставки.\n\n"
        f"{summary}\n\n"
        "Чат с флористом остаётся открыт: можно отправлять текст, фото, видео, "
        "GIF, стикеры, документы, голосовые и геолокацию.",
        reply_markup=get_menu_for_user(message.from_user.id),
    )


@router.message(
    ClientAssortmentStates.delivery_details,
    F.text == PROVIDE_ADDRESS_IN_CHAT_TEXT,
)
async def provide_address_in_chat(message: Message, state: FSMContext):
    """Фиксирует выбор клиента сообщить адрес напрямую в открытом чате."""
    data = await state.get_data()
    request_id = data.get("delivery_request_id")
    active = get_request_by_user(message.from_user.id)
    details = "Клиент сообщит и согласует адрес напрямую в чате с флористом."
    if (
        not active
        or active["id"] != request_id
        or not save_order_delivery_details(message.from_user.id, request_id, details)
    ):
        await message.answer("❌ Не удалось сохранить способ передачи адреса.")
        return
    if active.get("admin_id"):
        try:
            await message.bot.send_message(
                active["admin_id"],
                f"🚚 Заказ #{request_id}: клиент хочет сообщить и согласовать "
                "адрес доставки непосредственно в чате.",
            )
        except Exception:
            logger.exception("Не удалось уведомить флориста об адресе #%s", request_id)
    active = get_request_by_user(message.from_user.id)
    await _finish_purchase(message, state, active)


@router.message(ClientAssortmentStates.delivery_details)
async def receive_delivery_details(message: Message, state: FSMContext):
    """Принимает адрес текстом, контактом, геолокацией или любым вложением."""
    data = await state.get_data()
    request_id = data.get("delivery_request_id")
    active = get_request_by_user(message.from_user.id)
    details = (
        getattr(message, "text", None)
        or message.caption
        or f"Данные доставки отправлены вложением: {message.content_type}"
    )
    if (
        not active
        or active["id"] != request_id
        or not save_order_delivery_details(message.from_user.id, request_id, details)
    ):
        await message.answer("❌ Не удалось сохранить данные доставки.")
        return

    if active.get("admin_id"):
        try:
            await message.bot.send_message(
                active["admin_id"],
                f"🚚 Клиент отправил данные доставки по заказу #{request_id}:",
            )
            await message.bot.copy_message(
                chat_id=active["admin_id"],
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )
        except Exception:
            logger.exception("Не удалось переслать адрес заказа #%s", request_id)
    active = get_request_by_user(message.from_user.id)
    await _finish_purchase(message, state, active)


@router.callback_query(StateFilter(None), F.data.startswith("order_problem:"))
async def start_order_problem(callback: CallbackQuery, state: FSMContext):
    """Открывает форму новой заявки по уже доставленному заказу."""
    order_id = _callback_product_id(callback.data)
    order = (
        get_delivered_order_for_user(order_id, callback.from_user.id)
        if order_id is not None
        else None
    )
    if not order:
        await callback.answer("Этот заказ недоступен", show_alert=True)
        return
    active = get_request_by_user(callback.from_user.id)
    if active:
        await callback.answer(
            f"Сначала завершите активную заявку #{active['id']}.",
            show_alert=True,
        )
        return
    await state.set_data({"support_order_id": order_id})
    await state.set_state(FloristStates.waiting_support_message)
    await callback.message.answer(
        f"⚠️ Опишите проблему с заказом #{order_id}. Можно отправить текст, "
        "фото, видео, документ, голосовое или геолокацию.",
        reply_markup=cancel_client_request_menu,
    )
    await callback.answer()
