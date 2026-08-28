from aiogram import Router, F
from aiogram.types import Message

from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from app.state.admin import NewsStates
from app.filters.admin import IsAdmin
from data.admins import is_admin
from app.services.news_service import (
    save_news,
    get_news,
    delete_news,
    get_news_by_id,
    update_news
)
from app.keyboards.admin_news import (
    CANCEL_NEWS_TEXT,
    cancel_news_menu,
    delete_confirm_menu,
    edit_news_menu,
    news_manage_menu,
    publish_confirm_menu,
    skip_photo_menu,
)
from app.keyboards.admin import admin_menu
from app.services.mailing_service import send_news
from app.services.news_formatter import format_news_message
from app.validator.content import (
    NEWS_TEXT_MAX,
    NEWS_TITLE_MAX,
    validate_length,
)


router = Router()

# Защита назначается один раз на весь административный роутер. Теперь ни один
# текущий или будущий message-обработчик новостей не доступен обычному клиенту.
router.message.filter(IsAdmin())


@router.message(StateFilter(None), F.text == "📰 Добавить новость")
async def start_news(message: Message, state: FSMContext):

    # проверка сотрудника
    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return


    await message.answer(
        "📰 Добавление новости\n\n"
        "Введите заголовок новости:"
    )

    await state.set_state(
        NewsStates.title
    )

# Текстовые состояния фильтруются до вызова обработчика: нетекстовый контент
# не попадёт в проверки строк и не повредит накопленные FSM-данные.
@router.message(NewsStates.title, F.text)
async def get_news_title(
    message: Message,
    state: FSMContext
):

    valid, title = validate_length(message.text, NEWS_TITLE_MAX, "Заголовок")
    if not valid:
        await message.answer(title)
        return
    await state.update_data(title=title)


    await message.answer(
        "Введите текст новости:"
    )


    await state.set_state(
        NewsStates.text
    )

@router.message(NewsStates.text, F.text)
async def get_news_text(
    message: Message,
    state: FSMContext
):

    valid, text = validate_length(message.text, NEWS_TEXT_MAX, "Текст новости")
    if not valid:
        await message.answer(text)
        return
    await state.update_data(text=text)


    await message.answer(
        "📸 Отправьте фотографию новости\n\n"
        "Или нажмите кнопку, если фото не нужно.",
        reply_markup=skip_photo_menu
    )


    await state.set_state(
        NewsStates.photo
    )

@router.message(NewsStates.photo, F.text == "⏭ Пропустить фото")
async def skip_news_photo(
    message: Message,
    state: FSMContext
):

    data = await state.get_data()


    saved = save_news(
        title=data["title"],
        text=data["text"],
        photo=None
    )

    if not saved:
        # Не очищаем NewsStates.photo: администратор может повторить сохранение
        # без повторного ввода заголовка и текста.
        await message.answer(
            "❌ Не удалось сохранить новость. Попробуйте ещё раз."
        )
        return

    await message.answer(
        "✅ Новость успешно сохранена.",
        reply_markup=admin_menu
    )


    await state.clear()

@router.message(NewsStates.photo, F.photo)
async def get_news_photo(
    message: Message,
    state: FSMContext
):

    photo = message.photo[-1]

    await state.update_data(
        photo=photo.file_id
    )

    data = await state.get_data()


    # Сначала подтверждаем commit, и только затем сообщаем об успехе.
    saved = save_news(
        title=data["title"],
        text=data["text"],
        photo=data["photo"]
    )

    if not saved:
        await message.answer(
            "❌ Не удалось сохранить новость с фотографией. "
            "Попробуйте отправить фото ещё раз."
        )
        return

    await message.answer(
        "✅ Новость успешно сохранена!\n\n"
        f"📰 Заголовок:\n{data['title']}\n\n"
        f"📝 Текст:\n{data['text']}\n\n"
        "📷 Фото сохранено.",
        reply_markup=admin_menu
    )

    # чистим состояние 
    await state.clear()

@router.message(StateFilter(None), F.text == "📋 Список новостей")
async def show_news(message: Message):

    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return


    news = get_news()


    if not news:
        await message.answer(
            "📰 Новостей пока нет."
        )
        return


    await message.answer(
        "📰 Последние новости:"
    )


    for index, item in enumerate(news, start=1):
        caption = (
            f"Новость ID: #{item['id']}\n"
            f"📅 {item['created_at']}\n\n"
            f"📌 {item['title']}\n\n"
            f"{item['text']}"
        )


        if item["photo"]:

            await message.answer_photo(
                photo=item["photo"],
                caption=caption
            )

        else:

            await message.answer(
                caption
            )

    await message.answer(
        "Выберите действие:",
        reply_markup=news_manage_menu
    )

@router.message(StateFilter(None), F.text == "🗑 Удалить новость")
async def start_delete_news(
    message: Message,
    state: FSMContext
):

    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return


    await message.answer(
        "🗑 Удаление новости\n\n"
        "Введите ID новости, которую нужно удалить:"
    )


    await state.set_state(
        NewsStates.delete_id
    )

@router.message(
    StateFilter(None, NewsStates),
    F.text == "⬅️ Назад в админку"
)
async def back_to_admin(message: Message, state: FSMContext):

    await state.clear()

    await message.answer(
        "🔐 Панель администратора",
        reply_markup=admin_menu
    )



@router.message(NewsStates.delete_id, F.text)
async def process_delete_news(
    message: Message,
    state: FSMContext
):

    if not message.text.isdigit():

        await message.answer(
            "❌ Введите только число ID новости."
        )
        return


    news_id = int(message.text)


    news = get_news_by_id(
        news_id
    )


    if not news:

        await message.answer(
            "❌ Такая новость не найдена."
        )
        return


    await state.update_data(
        delete_news_id=news_id
    )


    await message.answer(
        "📰 Найдена новость:\n\n"
        f"📅 {news['created_at']}\n\n"
        f"📌 {news['title']}\n\n"
        f"{news['text']}\n\n"
        "⚠️ Удалить эту новость?",
        reply_markup=delete_confirm_menu
    )


    await state.set_state(
        NewsStates.delete_confirm
    )

@router.message(NewsStates.delete_confirm, F.text)
async def confirm_delete_news(
    message: Message,
    state: FSMContext
):

    data = await state.get_data()

    news_id = data["delete_news_id"]


    if message.text == "✅ Да, удалить":

        result = delete_news(
            news_id
        )


        if result:

            await message.answer(
                f"✅ Новость #{news_id} удалена.",
                reply_markup=admin_menu
            )

        else:

            await message.answer(
                "❌ Ошибка удаления.",
                reply_markup=admin_menu
            )


    elif message.text == CANCEL_NEWS_TEXT:

        await message.answer(
            "❌ Удаление отменено.",
            reply_markup=admin_menu
        )


    await state.clear()

# ждем изменение новостей 
@router.message(StateFilter(None), F.text == "✏️ Изменить новость")
async def start_edit_news(
    message: Message,
    state: FSMContext
):
    """
    Начало редактирования новости.
    """

    # Проверка прав администратора
    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return
    
    await message.answer(
        "✏️ Редактирование новости\n\n"
        "Введите ID новости, которую хотите изменить:",
        reply_markup=cancel_news_menu
    )
    # ожидание ввода числа 
    await state.set_state(
        NewsStates.edit_id
    )

# Кнопку отмены не передаём обработчику ID: её должен получить общий
# обработчик отмены ниже и полностью очистить FSM-контекст.
@router.message(
    NewsStates.edit_id,
    F.text,
    F.text != CANCEL_NEWS_TEXT
)
async def process_edit_id(
    message: Message,
    state: FSMContext
):
    """
    Получение ID новости для редактирования.
    """

    if not message.text.isdigit():

        await message.answer(
            "❌ Введите только число ID."
        )
        return

    # получения id 
    news_id = int(message.text)

    # передаем id 
    news = get_news_by_id(
        news_id
    )


    if not news:

        await message.answer(
            f"❌ Новость #{news_id} не найдена."
        )
        return


    await state.update_data(
        edit_news_id=news_id
    )


    await message.answer(
        "📰 Найдена новость:\n\n"
        f"📅 {news['created_at']}\n\n"
        f"📌 {news['title']}\n\n"
        f"{news['text']}\n\n"
        "Что хотите изменить?",
        reply_markup=edit_news_menu
    )


    await state.set_state(
        NewsStates.edit_field
    )

@router.message(
    NewsStates.edit_field,
    F.text == "📰 Изменить заголовок"
)
async def edit_title(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "📰 Введите новый заголовок:",
        reply_markup=cancel_news_menu
    )

    await state.update_data(
        edit_field="title"
    )

    await state.set_state(
        NewsStates.edit_value
    )


@router.message(
    NewsStates.edit_field,
    F.text == "📝 Изменить текст"
)
async def edit_text(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "📝 Введите новый текст новости:",
        reply_markup=cancel_news_menu
    )

    await state.update_data(
        edit_field="text"
    )

    await state.set_state(
        NewsStates.edit_value
    )


@router.message(
    NewsStates.edit_field,
    F.text == "📷 Изменить фото"
)
async def edit_photo(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "📷 Отправьте новое фото:",
        reply_markup=cancel_news_menu
    )

    await state.update_data(
        edit_field="photo"
    )

    await state.set_state(
        NewsStates.edit_value
    )


@router.message(NewsStates.edit_value, F.photo)
async def process_edit_photo(
    message: Message,
    state: FSMContext
):
    """Сохраняет Telegram file_id новой фотографии новости."""
    data = await state.get_data()

    # Фото разрешено только после явного выбора пункта «Изменить фото».
    # Если администратор редактировал текстовое поле, фото не должно случайно
    # превратиться в заголовок или текст новости.
    if data.get("edit_field") != "photo":
        await message.answer(
            "❌ Для выбранного поля нужно отправить текст."
        )
        return

    news_id = data.get("edit_news_id")
    if not news_id:
        await state.clear()
        await message.answer(
            "❌ Не удалось определить новость. Начните редактирование заново."
        )
        return

    # Telegram уже хранит загруженный файл; в SQLite сохраняем его file_id,
    # чтобы позднее отправлять фото без повторной загрузки на сервер.
    photo_file_id = message.photo[-1].file_id
    result = update_news(
        news_id,
        "photo",
        photo_file_id
    )

    if result:
        await message.answer(
            "✅ Фотография новости успешно изменена."
        )
    else:
        await message.answer(
            "❌ Не удалось изменить фотографию новости."
        )

    await state.clear()


@router.message(StateFilter(NewsStates), ~F.text)
async def news_message_has_wrong_type(message: Message):
    """Оставляет админа на текущем шаге при неподходящем типе сообщения."""
    # Корректные фотографии уже обрабатываются фото-обработчиками выше.
    await message.answer(
        "✍️ Отправьте текст или фотографию, если она запрошена на этом шаге."
    )



# Текст отмены исключён из сохраняемых значений, поэтому он никогда не
# попадёт в базу как заголовок или текст новости.
@router.message(
    NewsStates.edit_value,
    F.text,
    F.text != CANCEL_NEWS_TEXT
)
async def process_edit_value(
    message: Message,
    state: FSMContext
):
    """
    Сохраняет новое значение новости.
    """

    data = await state.get_data()


    news_id = data["edit_news_id"]
    field = data["edit_field"]


    # При редактировании фотографии текст не является допустимым значением.
    # Оставляем состояние активным, чтобы администратор мог отправить фото.
    if field == "photo":
        await message.answer(
            "📷 Пожалуйста, отправьте фотографию, а не текст."
        )
        return


    value = message.text

    maximum = NEWS_TITLE_MAX if field == "title" else NEWS_TEXT_MAX
    field_name = "Заголовок" if field == "title" else "Текст новости"
    valid, value = validate_length(value, maximum, field_name)
    if not valid:
        await message.answer(value)
        return


    result = update_news(
        news_id,
        field,
        value
    )


    if result:

        await message.answer(
            "✅ Новость успешно изменена."
        )

    else:

        await message.answer(
            "❌ Не удалось изменить новость."
        )


    await state.clear()



# Обработчик ограничен только состояниями редактирования и не конфликтует с
# одноимёнными кнопками отмены удаления и публикации.
@router.message(
    StateFilter(
        NewsStates.edit_id,
        NewsStates.edit_field,
        NewsStates.edit_value
    ),
    F.text == CANCEL_NEWS_TEXT
)
async def cancel_edit_news(
    message: Message,
    state: FSMContext
):
    """
    Отмена редактирования новости.
    """

    await state.clear()

    await message.answer(
        "❌ Редактирование отменено.",
        reply_markup=news_manage_menu
    )

@router.message(StateFilter(None), F.text == "📢 Опубликовать")
async def start_publish_news(
    message: Message,
    state: FSMContext
):

    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return


    await message.answer(
        "📢 Публикация новости\n\n"
        "Введите ID новости:"
    )


    await state.set_state(
        NewsStates.publish_id
    )

@router.message(NewsStates.publish_id, F.text)
async def process_publish_id(
    message: Message,
    state: FSMContext
):

    if not message.text.isdigit():

        await message.answer(
            "❌ Введите только число ID новости."
        )
        return


    news_id = int(message.text)


    news = get_news_by_id(
        news_id
    )


    if not news:

        await message.answer(
            "❌ Новость с таким ID не найдена."
        )
        return


    await state.update_data(
        publish_news_id=news_id
    )


    preview = format_news_message(news)


    if news["photo"]:

        await message.answer_photo(
            photo=news["photo"],
            caption=preview
        )


        await message.answer(
            "📢 Отправить эту новость клиентам?",
            reply_markup=publish_confirm_menu
        )

    else:

        await message.answer(
            preview
        )


        await message.answer(
            "📢 Отправить эту новость клиентам?",
            reply_markup=publish_confirm_menu
        )


    await state.set_state(
        NewsStates.publish_confirm
    )

@router.message(NewsStates.publish_confirm, F.text)
async def process_publish_confirm(
    message: Message,
    state: FSMContext,
    bot
):

    data = await state.get_data()


    news_id = data["publish_news_id"]


    if message.text == CANCEL_NEWS_TEXT:

        await message.answer(
            "❌ Рассылка отменена.",
            reply_markup=admin_menu
        )

        await state.clear()
        return



    if message.text == "✅ Отправить":

        news = get_news_by_id(
            news_id
        )


        if not news:

            await message.answer(
                "❌ Новость не найдена.",
                reply_markup=admin_menu
            )

            await state.clear()
            return



        await message.answer(
            "📢 Рассылка началась..."
        )


        result = await send_news(
            bot,
            news
        )

        if result.aborted_reason:
            await message.answer(
                "❌ Рассылка не запущена.\n\n"
                f"Причина: {result.aborted_reason}",
                reply_markup=admin_menu
            )
            await state.clear()
            return

        failure_details = ""
        if result.failures:
            failure_details = "\n\nПричины ошибок:\n" + "\n".join(
                f"• {reason}: {count}"
                for reason, count in result.failures.items()
            )

        await message.answer(
            "📢 Рассылка завершена!\n\n"
            f"👥 Получателей: {result.total}\n"
            f"✅ Отправлено: {result.success}\n"
            f"❌ Ошибок: {result.failed}"
            f"{failure_details}",
            reply_markup=admin_menu
        )


    await state.clear()
