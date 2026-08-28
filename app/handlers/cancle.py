from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from app.services.profile_service_db import profile_exists
from app.keyboards.profile import (
    profile_exist_menu,
    profile_new_menu
)


router = Router()

CANCEL_BUTTON_TEXT = "❌ Отменить"


@router.message(
    # Кнопка работает в любом активном FSM-состоянии,
    # включая все шаги регистрации и редактирования профиля.
    StateFilter("*"),
    F.text == CANCEL_BUTTON_TEXT
)
async def cancel_process(
    message: Message,
    state: FSMContext
):

    # Сначала удаляем и состояние, и все временные данные формы.
    await state.clear()

    if profile_exists(message.from_user.id):

        await message.answer(
            "❌ Действие отменено.",
            reply_markup=profile_exist_menu
        )

    else:

        await message.answer(
            "❌ Заполнение профиля отменено.",
            reply_markup=profile_new_menu
        )
