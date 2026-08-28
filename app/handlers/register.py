from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from app.state.profile import ProfileStates
from app.keyboards.profile_process import (
    profile_required_menu,
    profile_process_menu
)
from app.keyboards.contact import contact_button
from app.keyboards.reply import get_menu_for_user

from app.validator.profile import (
    validate_name,
    validate_phone,
    validate_birth_date,
    validate_important_dates
)

from app.services.profile_service import format_profile
from app.services.profile_service_db import save_profile

router = Router()

# Текст должен полностью совпадать с текстом кнопки в клавиатуре.
# Единая константа защищает обработчики от случайных расхождений.
SKIP_BUTTON_TEXT = "⏭️ Пропустить"


async def _save_completed_profile(
    message: Message,
    state: FSMContext,
    profile: dict,
) -> bool:
    """Завершает регистрацию только после подтверждённого commit в БД."""
    saved = save_profile(
        user_id=message.from_user.id,
        profile=profile,
    )
    if not saved:
        # Состояние и введённые данные не очищаем: пользователь сможет повторить
        # последний шаг, когда база данных снова станет доступна.
        await message.answer(
            "❌ Не удалось сохранить профиль. Данные формы не потеряны — "
            "попробуйте отправить ответ ещё раз.",
            reply_markup=profile_process_menu,
        )
        return False

    await state.clear()
    await message.answer(
        format_profile(profile),
        # После регистрации меню сразу учитывает ADMIN_IDS. Администратору не
        # нужно повторно отправлять /start, чтобы увидеть админ-панель.
        reply_markup=get_menu_for_user(message.from_user.id),
    )
    return True

@router.message(StateFilter(None), F.text == "📝 Заполнить профиль")
async def start_profile(message: Message, state: FSMContext):

    await state.set_state(ProfileStates.name)

    await message.answer(
        "📝 Шаг 1 из 6\n\n"
        "👤 Как вас зовут?",
        reply_markup=profile_required_menu
    )

# Каждый текстовый FSM-шаг принимает только сообщения с message.text.
# Фото, стикеры и другие типы контента не попадут в валидаторы как None.
@router.message(ProfileStates.name, F.text)
async def get_name(message: Message, state: FSMContext):

    is_valid, result = validate_name(message.text)

    if not is_valid:
        await message.answer(
            result,
            reply_markup=profile_required_menu
        )

        return 

    await state.update_data(name=result)

    await state.set_state(ProfileStates.birthday)

    await message.answer(
        "🎂 Шаг 2 из 6\n\n"
        "Введите дату рождения.\n"
        "Например: 15.08.2002",
        reply_markup=profile_required_menu
    )

@router.message(ProfileStates.birthday, F.text)
async def get_birthday(message: Message, state: FSMContext):

    is_valid, birthday = validate_birth_date(message.text)

    if not is_valid:
        await message.answer(
            birthday,
            reply_markup=profile_required_menu
        )
        return

    await state.update_data(birthday=birthday)

    await state.set_state(ProfileStates.favorite_flowers)

    await message.answer(
        "🌸 Шаг 3 из 6\n\n"
        "Какие цветы вы любите и какие вы не любите?\n"
        "Если хотите пропустить — нажмите кнопку.",
        reply_markup=profile_process_menu
    )

@router.message(
    ProfileStates.favorite_flowers,
    F.text,
    F.text != SKIP_BUTTON_TEXT
)
async def get_favorite_flowers(
    message: Message,
    state: FSMContext
):

    await state.update_data(
        favorite_flowers=message.text
    )

    await state.set_state(
        ProfileStates.phone
    )

    await message.answer(
        "📞 Шаг 4 из 6\n\n"
        "Введите номер телефона или нажмите кнопку ниже.",
        reply_markup=contact_button
    )

@router.message(
    ProfileStates.favorite_flowers,
    F.text == SKIP_BUTTON_TEXT
)
async def skip_favorite_flowers(message: Message, state: FSMContext):

    # Не сохраняем текст кнопки как предпочтение пользователя.
    await state.update_data(favorite_flowers=None)
    await state.set_state(ProfileStates.phone)

    await message.answer(
        "📞 Шаг 4 из 6\n\n"
        "Введите номер телефона или нажмите кнопку ниже, чтобы отправить номер телефона\n\n"
        "Например: +79991234567",
        reply_markup=contact_button
    )

# получаем быстрое сообщение контакта, состояние и ввод пользователем сообщение 
@router.message(ProfileStates.phone, F.contact)
async def get_phone_contact(
    message: Message,
    state: FSMContext
):
    # получаем номер телефона 
    phone = message.contact.phone_number

    await state.update_data(
        phone=phone
    )

    await state.set_state(
        ProfileStates.important_dates
    )

    await message.answer(
            "📅 Шаг 5 из 6\n\n"
            "Укажите важные даты: каждое событие с новой строки "
            "в формате «Событие — ДД.ММ».\n\n"
            "Например:\n"
            "• День рождения мамы — 15.04\n"
            "• Годовщина — 20.06\n\n"
            "Если пока нет — нажмите «⏭️ Пропустить».",
            reply_markup=profile_process_menu
        )

@router.message(ProfileStates.phone, F.text)
async def get_phone(message: Message, state: FSMContext):

    is_valid, phone = validate_phone(message.text) # проверка валидности номера 
    # обработка ошибок 
    if not is_valid:
        await message.answer(
            phone,
            reply_markup=profile_required_menu
        )
        return
    # получаем верный номер телефона 
    await state.update_data(phone=phone)
    # обновляем шаг 
    await state.set_state(ProfileStates.important_dates)

    await message.answer(
        "📅 Шаг 5 из 6\n\n"
        "Укажите важные даты: каждое событие с новой строки "
        "в формате «Событие — ДД.ММ».\n\n"
        "Например:\n"
        "• День рождения мамы — 15.04\n"
        "• Годовщина — 20.06\n\n"
        "Если пока нет — нажмите «⏭️ Пропустить».",
        reply_markup=profile_process_menu
    )

@router.message(
    ProfileStates.important_dates,
    F.text,
    F.text != SKIP_BUTTON_TEXT
)
async def get_important_dates(message: Message, state: FSMContext):

    is_valid, dates = validate_important_dates(message.text)

    if not is_valid:
        await message.answer(
            dates,
            reply_markup=profile_process_menu
        )
        return

    await state.update_data(
        important_dates=dates
    )

    await state.set_state(ProfileStates.comment)

    await message.answer(
        "💬 Шаг 6 из 6\n\n"
        "Оставьте комментарий.\n\n"
        "Например:\n"
        "• Люблю белые букеты\n"
        "• Не люблю лилии\n\n"
        "Если комментариев нет — нажмите «⏭️ Пропустить».",
        reply_markup=profile_process_menu
    )

@router.message(
    ProfileStates.important_dates,
    F.text == SKIP_BUTTON_TEXT
)
async def skip_important_dates(
    message: Message,
    state: FSMContext
):

    # Пустое значение явно записываем как None для корректного вывода профиля.
    await state.update_data(
        important_dates=None
    )

    await state.set_state(
        ProfileStates.comment
    )

    await message.answer(
        "💬 Шаг 6 из 6\n\n"
        "Оставьте комментарий.\n\n"
        "Если комментариев нет — нажмите «⏭️ Пропустить».",
        reply_markup=profile_process_menu
    )

@router.message(
    ProfileStates.comment,
    F.text,
    F.text != SKIP_BUTTON_TEXT
)
async def get_comment(
    message: Message,
    state: FSMContext
):

    await state.update_data(
        comment=message.text
    )

    profile = await state.get_data()
    # Сообщение об успехе отправит helper только при save_profile() == True.
    await _save_completed_profile(message, state, profile)

@router.message(
    ProfileStates.comment,
    F.text == SKIP_BUTTON_TEXT
)
async def skip_comment(message: Message, state: FSMContext):

    # Кнопка завершает регистрацию без пользовательского комментария.
    await state.update_data(comment=None)

    profile = await state.get_data()

    await _save_completed_profile(message, state, profile)


@router.message(StateFilter(ProfileStates), ~F.text)
async def registration_message_must_be_text(message: Message):
    """Сохраняет текущий шаг формы при получении неподходящего контента."""
    # Контакт на шаге телефона обрабатывается выше. Сюда попадут только фото,
    # стикеры, документы и другие сообщения, для которых ожидается текст.
    await message.answer(
        "✍️ Пожалуйста, отправьте ответ текстовым сообщением."
    )



