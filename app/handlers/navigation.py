from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from app.keyboards.profile import profile_exist_menu
from app.keyboards.reply import get_menu_for_user



router = Router()


# Возвращение в личный кабинет
@router.message(StateFilter(None), F.text == "🔙 Вернуться в профиль")
async def return_to_profile(
    message: Message
):

    await message.answer(
        "👤 Личный кабинет",
        reply_markup=profile_exist_menu
    )


# Возвращение в главное меню
@router.message(F.text == "⬅️ Главное меню")
async def back_to_menu(
    message: Message,
    state: FSMContext,
):
    # Выход из каталога должен очистить его FSM, иначе категории продолжат
    # перехватывать сообщения уже в главном меню.
    await state.clear()
    await message.answer(
        "Главное меню",
        reply_markup=get_menu_for_user(
            message.from_user.id
        )
    )



