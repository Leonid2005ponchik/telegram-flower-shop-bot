import logging

from aiogram import Router, F # для быстрого получения сообщение 
from aiogram.types import Message # сообщение 
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

# иморт файлов работы с админкой
from data.admins import is_admin
from app.filters.admin import IsAdmin
from app.keyboards.admin import admin_menu, add_admin_cancel_menu
from app.keyboards.reply import get_menu_for_user
from app.services.birthday_promo_service import get_birthday_clients
from app.services.reminder_service import MOSCOW_TZ
from app.services.review_service import get_all_reviews, set_review_publication
from app.keyboards.reviews import review_moderation_keyboard
from aiogram.types import CallbackQuery
from datetime import datetime
from app.services.admin_service import add_database_admin
from app.config import SHOP_NAME
from app.state.admin import AdminStates
from data.admins import ADMINS, get_admin_ids

# пути 
router = Router()
logger = logging.getLogger(__name__)

# Единая граница доступа применяется ко всем message-обработчикам роутера.
# Внутренние проверки ниже оставлены как дополнительная защита бизнес-логики.
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

# обработчик админ панели 
@router.message(StateFilter(None), F.text == "🔐 Админ-панель")
async def open_admin_panel(message: Message):
    """
    Вход в админ-панель.
    Доступ только для сотрудников.
    """
    # получаем id пользователя 
    user_id = message.from_user.id

    # Проверяем права
    if not is_admin(user_id):
        await message.answer(
            "⛔ У вас нет доступа к админ-панели."
        )
        return


    await message.answer(
        "🔐 Админ-панель\n\n"
        "Выберите нужный раздел:",
        reply_markup=admin_menu
    )

@router.message(StateFilter(None), F.text == "⬅️ Главное меню")
async def back_to_main_menu(
    message: Message,
    state: FSMContext
):
    """
    Возвращает пользователя в главное меню.
    """

    # На всякий случай выходим из любого состояния FSM
    await state.clear()

    await message.answer(
        "🏠 Главное меню",
        reply_markup=get_menu_for_user(
            message.from_user.id
        )
    )


@router.message(StateFilter(None), F.text == "🎂 Именинники сегодня")
async def show_today_birthdays(message: Message):
    """Показывает администраторам те же промокоды, что получили клиенты."""
    today = datetime.now(MOSCOW_TZ).date()
    clients = get_birthday_clients(today)
    if clients is None:
        await message.answer("❌ Не удалось прочитать список именинников.")
        return
    if not clients:
        await message.answer("🎂 Сегодня клиентов-именинников нет.")
        return

    lines = [f"🎂 Именинники сегодня — {today:%d.%m.%Y}\n"]
    for client in clients:
        lines.append(
            f"👤 {client.get('name') or 'Имя не указано'}\n"
            f"📅 {client.get('birthday')}\n"
            f"🎁 {client['promo_code']}"
        )
    await message.answer("\n\n".join(lines))


@router.message(StateFilter(None), F.text == "📝 Все отзывы")
async def show_all_reviews(message: Message):
    """Показывает сотрудникам все оценки, а не только публичные хорошие отзывы."""
    reviews = get_all_reviews()
    if reviews is None:
        await message.answer("❌ Не удалось загрузить отзывы.")
        return
    if not reviews:
        await message.answer("📝 Отзывов пока нет.")
        return
    for review in reviews:
        visibility = "виден клиентам" if review["is_published"] else "только админам"
        caption = (
            f"📝 Отзыв #{review['id']}\n"
            f"🛒 Заказ #{review['request_id']}\n"
            f"👤 User ID: {review['user_id']}\n"
            f"⭐ Оценка: {review['rating']}/5\n"
            f"👁 {visibility}\n\n"
            f"{review['text']}"
        )
        if review.get("photo"):
            await message.answer_photo(
                review["photo"],
                caption=caption,
                reply_markup=review_moderation_keyboard(
                    review["id"], bool(review["is_published"])
                ),
            )
        else:
            await message.answer(
                caption,
                reply_markup=review_moderation_keyboard(
                    review["id"], bool(review["is_published"])
                ),
            )


def _review_id(callback_data: str) -> int | None:
    try:
        return int(callback_data.rsplit(":", 1)[1])
    except (AttributeError, IndexError, TypeError, ValueError):
        return None


@router.callback_query(
    StateFilter(None),
    F.data.startswith("review_publish:"),
)
async def publish_review(callback: CallbackQuery):
    """Одобряет публичный показ только хорошего отзыва с фотографией."""
    review_id = _review_id(callback.data)
    if review_id is None or not set_review_publication(review_id, True):
        await callback.answer(
            "Можно публиковать только отзывы 4–5 звёзд с фотографией",
            show_alert=True,
        )
        return
    await callback.message.edit_reply_markup(
        reply_markup=review_moderation_keyboard(review_id, True)
    )
    await callback.answer("Отзыв опубликован")


@router.callback_query(
    StateFilter(None),
    F.data.startswith("review_hide:"),
)
async def hide_review(callback: CallbackQuery):
    """Немедленно убирает ранее одобренный отзыв из клиентского раздела."""
    review_id = _review_id(callback.data)
    if review_id is None or not set_review_publication(review_id, False):
        await callback.answer("Не удалось скрыть отзыв", show_alert=True)
        return
    await callback.message.edit_reply_markup(
        reply_markup=review_moderation_keyboard(review_id, False)
    )
    await callback.answer("Отзыв скрыт")


@router.message(StateFilter(None), F.text == "➕ Добавить администратора")
async def start_add_admin(message: Message, state: FSMContext):
    """Запрашивает Telegram ID нового администратора."""
    await state.set_state(AdminStates.add_admin_id)
    await message.answer(
        "➕ Введите Telegram ID нового администратора.\n\n"
        "Пользователь должен предварительно запустить этого бота командой /start.",
        reply_markup=add_admin_cancel_menu,
    )


@router.message(AdminStates.add_admin_id, F.text)
async def finish_add_admin(message: Message, state: FSMContext):
    """Проверяет Telegram-чат и сохраняет права администратора в SQLite."""
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите положительный числовой Telegram ID.")
        return
    new_admin_id = int(message.text)
    if is_admin(new_admin_id):
        await message.answer("ℹ️ Этот пользователь уже является администратором.")
        return
    try:
        chat = await message.bot.get_chat(new_admin_id)
    except Exception:
        await message.answer(
            "❌ Бот не видит этого пользователя. Попросите его сначала нажать /start, "
            "затем повторите добавление."
        )
        return

    if not add_database_admin(new_admin_id, message.from_user.id):
        await message.answer("❌ Не удалось сохранить администратора. Попробуйте ещё раз.")
        return
    await state.clear()
    await message.answer(
        f"✅ Администратор {chat.full_name} ({new_admin_id}) добавлен.",
        reply_markup=admin_menu,
    )
    try:
        await message.bot.send_message(
            new_admin_id,
            f"🔐 Вам предоставлен доступ к админ-панели бота «{SHOP_NAME}».",
            reply_markup=admin_menu,
        )
    except Exception:
        # Права уже сохранены; ошибка уведомления не должна откатывать их.
        logger.exception(
            "Администратор %s добавлен, но уведомить его не удалось",
            new_admin_id,
        )


@router.message(StateFilter(None), F.text == "👥 Список администраторов")
async def show_admin_list(message: Message):
    """Показывает аварийных владельцев из .env и администраторов из БД."""
    lines = ["👥 Администраторы бота:\n"]
    for admin_id in get_admin_ids():
        role = "владелец (.env)" if admin_id in ADMINS else "добавлен в боте"
        lines.append(f"• {admin_id} — {role}")
    await message.answer("\n".join(lines))
