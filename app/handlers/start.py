from aiogram import Router  # роутер для обращения 
from aiogram.filters import CommandStart # фильтр запуска 
from aiogram.types import Message # подсказки 
from aiogram.fsm.context import FSMContext

from app.config import SHOP_NAME
from app.keyboards.reply import get_main_menu # подключаем кнопки 
from app.services.content_service import get_tip_of_day, should_show_tip
from app.services.reminder_service import send_due_reminders_for_user
from data.admins import is_admin # проверка на админа 
from app.services.user_service import add_user


router = Router() # получаем обращение 

@router.message(CommandStart()) # если команда старт 

# асинхронная команда для старта 
async def cmd_start(message: Message, state: FSMContext) -> None:
    """
    Обработчик команды /start.
    """ 

    # /start — полноценная точка перезапуска пользовательского сценария.
    # Без очистки старое состояние регистрации/отзыва продолжало принимать
    # сообщения уже после показа главного меню.
    await state.clear()
    user_is_admin = is_admin(
        message.from_user.id
    )

    add_user(
        message.from_user.id
    )

    # /start запускает ту же защищённую от дублей проверку, что и ежедневный
    # фоновый цикл. Пользователь не пропустит напоминание после простоя бота.
    await send_due_reminders_for_user(
        message.bot,
        message.from_user.id,
    )





    await message.answer(
        f"🌸 Добро пожаловать в {SHOP_NAME}!\n\n"
        "Я — ваш виртуальный помощник и рад вас видеть!\n\n"
        "С моей помощью вы можете:\n"
        "💐 Узнать об ассортименте\n"
        "🚚 Ознакомиться с условиями доставки\n"
        "🕘 Узнать режим работы\n"
        "📞 Получить контакты магазина\n\n"
        "Выберите интересующий раздел в меню.\n\n"
        "Если у вас есть вопросы, выберите нужный раздел в меню ниже. 🌸",
        reply_markup=get_main_menu(
            is_admin=user_is_admin
        )
    )
    # возвращаем совет флориста рандомно 
    if should_show_tip():
        await message.answer(
            f"🌿 Совет флориста дня\n\n{get_tip_of_day()}"
        )
