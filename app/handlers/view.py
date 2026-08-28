from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import StateFilter

from app.services.profile_service import format_profile_end
from app.services.profile_service_db import get_profile

from app.keyboards.profile import (
    profile_new_menu,
    profile_new_menu_only
)

router = Router()


@router.message(StateFilter(None), F.text == "👀 Мой профиль")
async def my_profile(message: Message):

    profile = get_profile(
        message.from_user.id
    )

    if not profile:

        await message.answer(
            "❌ У вас еще нет заполненного профиля.\n\n"
            "Нажмите «📝 Заполнить профиль».",
            reply_markup=profile_new_menu
        )

        return

    await message.answer(
        format_profile_end(profile),
        reply_markup=profile_new_menu_only
    )
