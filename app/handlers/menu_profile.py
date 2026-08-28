from aiogram import Router, F # понимание ответа с тг и пути 
from aiogram.types import Message # сообщение типов 
from aiogram.filters import StateFilter

from app.keyboards.profile import (
    profile_new_menu,
    profile_exist_menu
)
from app.services.profile_service_db import profile_exists

router = Router() # пути 


@router.message(StateFilter(None), F.text == "👤 Личный кабинет")
async def profile(message: Message):

    exists = profile_exists(
        message.from_user.id
    )


    if exists:

        await message.answer(
            "👋 С возвращением!\n\n"
            "Профиль уже заполнен.",
            reply_markup=profile_exist_menu
        )

    else:

        await message.answer(
            "👋 Добро пожаловать в личный кабинет!\n\n"
            "Здесь вы сможете сохранить информацию о себе.\n\n"
            "Это поможет нам:\n"
            "🌸 учитывать ваши предпочтения;\n"
            "🎂 поздравлять с днём рождения;\n"
            "💐 быстрее подбирать букеты;\n"
            "📅 напоминать о важных датах.\n\n"
            "Заполнение профиля займёт всего пару минут.",
            reply_markup=profile_new_menu
        )
