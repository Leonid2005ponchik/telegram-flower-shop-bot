from aiogram import Router, F # понимание ответа с тг и пути 
from aiogram.filters import StateFilter
from aiogram.types import Message # сообщение типов 


from aiogram.fsm.context import FSMContext # переключение шагов и сохранения ответов 
from app.state.profile import ProfileEditStates # функция состояний 
from app.keyboards.profile_process import profile_required_menu
from app.validator.profile import (
    validate_name,
    validate_birth_date,
    validate_important_dates
)

from app.services.profile_service_db import (get_profile)

from app.keyboards.profile import (
    profile_exist_menu
)
from app.services.profile_service_db import update_profile_field
from app.keyboards.profile_edit import edit_profile_menu

router = Router() # пути 


async def _finish_profile_update(
    message: Message,
    state: FSMContext,
    updated: bool,
    success_text: str,
) -> None:
    """Показывает успех и очищает FSM только после реального обновления БД."""
    if not updated:
        # Оставляем текущее состояние активным: новое значение можно повторно
        # отправить после временной ошибки базы данных.
        await message.answer(
            "❌ Не удалось обновить профиль. Попробуйте ещё раз.",
            reply_markup=profile_required_menu,
        )
        return

    await state.clear()
    await message.answer(
        success_text,
        reply_markup=profile_exist_menu,
    )



@router.message(StateFilter(None), F.text == "✏️ Изменить профиль")
async def edit_profile(message: Message):

    await message.answer(
        "Что хотите изменить?",
        reply_markup=edit_profile_menu
    )


# предлагаем изменить имя 
@router.message(StateFilter(None), F.text == "👤 Имя")
async def edit_name(
    message: Message,
    state: FSMContext
):
    # ожидаем изменение состояние имени 
    await state.set_state(
        ProfileEditStates.name
    )
    # просим ввести новое имя 
    await message.answer(
        "Введите новое имя:",
        reply_markup=profile_required_menu
    )

# Проверка F.text выполняется раньше валидаторов и строковых методов. Поэтому
# нетекстовое сообщение не меняет профиль и оставляет пользователя на шаге.
@router.message(
    ProfileEditStates.name,
    F.text,
    F.text != "❌ Отменить"
)
async def update_name(
    message: Message,
    state: FSMContext
):
    # проверяем валидность 
    is_valid, name = validate_name(
        message.text
    )

    # если не валидно, возвращаем обратно 
    if not is_valid:

        await message.answer(
            name
        )

        return

    # получаем обновление через обращение в БД 
    updated = update_profile_field(
        user_id=message.from_user.id,
        field="name",
        value=name
    )

    await _finish_profile_update(
        message,
        state,
        updated,
        "✅ Имя успешно изменено!",
    )



@router.message(StateFilter(None), F.text == "🎂 День рождения")
async def edit_birthday(
    message: Message,
    state: FSMContext
):

    await state.set_state(
        ProfileEditStates.birthday
    )

    profile = get_profile(message.from_user.id)

    await message.answer(
        f"Текущая дата рождения: {profile['birthday']}\n\n"
        "Введите новую дату рождения.\n"
        "Например: 15.08.2002",
        reply_markup=profile_required_menu
    )   

@router.message(ProfileEditStates.birthday,
    F.text,
    F.text != "❌ Отменить")
async def update_birthday(
    message: Message,
    state: FSMContext
):

    is_valid, birthday = validate_birth_date(
        message.text
    )

    if not is_valid:

        await message.answer(
            birthday,
            reply_markup=profile_required_menu
        )
        return

    updated = update_profile_field(
        user_id=message.from_user.id,
        field="birthday",
        value=birthday
    )

    await _finish_profile_update(
        message,
        state,
        updated,
        "✅ Дата рождения успешно обновлена!",
    )

@router.message(StateFilter(None), F.text == "🌸 Любимые цветы")
async def edit_flowers(
    message: Message,
    state: FSMContext
):

    await state.set_state(
        ProfileEditStates.favorite_flowers
    )

    profile = get_profile(
        message.from_user.id
    )

    await message.answer(
        f"🌸 Текущие предпочтения:\n\n"
        f"{profile['favorite_flowers'] or '-'}\n\n"
        "Введите новые предпочтения.\n\n"
        "Например:\n"
        "Люблю: розы, пионы\n"
        "Не люблю: лилии",
        reply_markup=profile_required_menu
    )

@router.message(ProfileEditStates.favorite_flowers,
    F.text,
    F.text != "❌ Отменить")
async def update_flowers(
    message: Message,
    state: FSMContext
):

    flowers = message.text.strip()

    if len(flowers) < 3:

        await message.answer(
            "🌸 Напишите немного подробнее."
        )

        return


    updated = update_profile_field(
        user_id=message.from_user.id,
        field="favorite_flowers",
        value=flowers
    )

    await _finish_profile_update(
        message,
        state,
        updated,
        "✅ Цветочные предпочтения обновлены!",
    )

@router.message(StateFilter(None), F.text == "📅 Важные даты")
async def edit_important_dates(
    message: Message,
    state: FSMContext
):

    await state.set_state(
        ProfileEditStates.important_dates
    )

    profile = get_profile(
        message.from_user.id
    )

    await message.answer(
        f"📅 Текущие важные даты:\n"
        f"{profile['important_dates']}\n\n"
        "Введите важные даты: каждое событие с новой строки "
        "в формате «Событие — ДД.ММ».\n\n"
        "Например:\n"
        "• День рождения мамы — 15.04\n"
        "• Годовщина — 20.06",
        reply_markup=profile_required_menu
    )

@router.message(ProfileEditStates.important_dates,
    F.text,
    F.text != "❌ Отменить")
async def update_important_dates(
    message: Message,
    state: FSMContext
):

    is_valid, dates = validate_important_dates(
        message.text
    )

    if not is_valid:

        await message.answer(
            dates,
            reply_markup=profile_required_menu
        )

        return


    updated = update_profile_field(
        user_id=message.from_user.id,
        field="important_dates",
        value=dates
    )

    await _finish_profile_update(
        message,
        state,
        updated,
        "✅ Важные даты успешно обновлены!",
    )

@router.message(StateFilter(None), F.text == "💬 Комментарий")
async def edit_comment(
    message: Message,
    state: FSMContext
):

    await state.set_state(
        ProfileEditStates.comment
    )

    profile = get_profile(
        message.from_user.id
    )

    await message.answer(
        f"Текущий комментарий:\n"
        f"{profile['comment'] if profile['comment'] else '-'}\n\n"
        "Введите новый комментарий:",
        reply_markup=profile_required_menu
    )

@router.message(ProfileEditStates.comment,
    F.text,
    F.text != "❌ Отменить")
async def update_comment(
    message: Message,
    state: FSMContext
):

    comment = message.text

    updated = update_profile_field(
        user_id=message.from_user.id,
        field="comment",
        value=comment
    )

    await _finish_profile_update(
        message,
        state,
        updated,
        "✅ Комментарий успешно обновлён!",
    )


@router.message(StateFilter(ProfileEditStates), ~F.text)
async def profile_edit_message_must_be_text(message: Message):
    """Не позволяет нетекстовому сообщению прервать изменение профиля."""
    await message.answer(
        "✍️ Для изменения этого поля отправьте текстовое сообщение."
    )






