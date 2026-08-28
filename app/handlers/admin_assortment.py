from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from data.admins import is_admin # для админки 
from app.filters.admin import IsAdmin

from app.state.assortment import AssortmentStates # состояния 
# импорт модулей 
from app.keyboards.admin_assortment import (
    admin_assortment_menu,
    category_menu,
    save_product_menu,
    product_manage_menu,
    delete_confirm_menu,
    edit_product_menu,
    photo_menu,
    description_menu,
    edit_product_menu_without_photo,
    edit_product_menu_without_all,
    edit_product_menu_without_description,
    publish_confirm_menu,
    offline_sale_confirm_menu,
    unpublish_confirm_menu,
)
from app.keyboards.admin import admin_menu
from app.services.assortment_service import save_product
from app.services.assortment_service import get_products
from app.services.assortment_service import delete_product
from app.services.assortment_service import get_product_by_id
from app.services.assortment_service import update_product_field
from app.services.assortment_service import publish_product
from app.services.assortment_service import mark_product_sold_offline
from app.services.assortment_service import unpublish_product
from app.services.product_preview import create_product_caption
from app.validator.content import (
    PRODUCT_COMPOSITION_MAX,
    PRODUCT_DESCRIPTION_MAX,
    PRODUCT_TITLE_MAX,
    validate_length,
    validate_optional_length,
)

router = Router() # путь 

# Общий фильтр закрывает весь административный роутер ассортимента. Проверки
# is_admin внутри ключевых функций остаются дополнительным уровнем защиты.
router.message.filter(IsAdmin())


async def _finish_product_update(
    message: Message,
    state: FSMContext,
    updated: bool,
    success_text: str,
) -> None:
    """Завершает FSM-шаг только после подтверждённого обновления товара."""
    if not updated:
        # При ошибке сохраняем ID товара и введённое состояние для повтора.
        await message.answer(
            "❌ Не удалось изменить товар. Попробуйте ещё раз."
        )
        return

    await state.clear()
    await message.answer(
        success_text,
        reply_markup=admin_assortment_menu,
    )

@router.message(
    StateFilter(AssortmentStates),
    F.text == "❌ Отменить действие"
)
async def cancel_action(
    message: Message,
    state: FSMContext
):
    # очищаем любое состояние
    await state.clear()

    # возвращаем в меню управления ассортиментом
    await message.answer(
        "❌ Действие отменено.",
        reply_markup=admin_assortment_menu
    )

@router.message(StateFilter(None), F.text == "⬅️ В главную админ-панель")
async def back_to_main_admin(
    message: Message,
    state: FSMContext
):

    await state.clear()

    await message.answer(
        "🔐 Возврат в админ-панель",
        reply_markup=admin_menu
    )

@router.message(
    StateFilter(
        AssortmentStates.category,
        AssortmentStates.list_category
    ),
    F.text == "⬅️ В меню ассортимента"
)
async def back_to_assortment_menu(
    message: Message,
    state: FSMContext
):

    await state.clear()

    await message.answer(
        "🔐 Возврат в админ-панель",
        reply_markup=admin_assortment_menu
    )

@router.message(
    AssortmentStates.manage,
    F.text == "⬅️ К списку товаров"
)
async def back_to_products(
    message: Message,
    state: FSMContext
):

    await state.clear()

    await message.answer(
        "🔐 Возврат в админ-панель",
        reply_markup=admin_assortment_menu
    )




@router.message(StateFilter(None), F.text == "🌸 Ассортимент")
async def assortment_panel(message: Message):

    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return

    await message.answer(
        "📦 Управление ассортиментом\n\n"
        "Выберите действие:",
        reply_markup=admin_assortment_menu
    )

# если нажато добавить товар 
@router.message(StateFilter(None), F.text == "➕ Добавить товар")
async def start_add_product(
    message: Message,
    state: FSMContext
):
    # проверяем по id доступ к админке 
    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return
    # даем выбор категории, после предоставление сообщения 
    await message.answer(
        "📦 Добавление товара\n\n"
        "Выберите категорию:",
        reply_markup=category_menu
    )

    await state.set_state(
        AssortmentStates.category
    )
# категория всех позиций 
CATEGORY_MAP = {
    "🌹 Букеты": "bouquets",
    "🌿 Композиции": "compositions",
    "🎈 Воздушные шары": "balloons"
}

# Эти шаги работают со строками, поэтому отсекаем фото, стикеры, документы и
# другой контент до обращения к message.text.
@router.message(AssortmentStates.category, F.text)
async def get_category(
    message: Message,
    state: FSMContext
):

    if message.text not in CATEGORY_MAP:
        # выбираем категорию кнопкой 
        await message.answer(
            "Выберите категорию кнопкой."
        )

        return
    # ожидаем получение категории 
    await state.update_data(
        category=CATEGORY_MAP[
            message.text
        ]
    )

    await message.answer(
        "Введите название товара:"
    )

    await state.set_state(
        AssortmentStates.title
    )

@router.message(AssortmentStates.title, F.text)
async def get_title(
    message: Message,
    state: FSMContext
):

    valid, title = validate_length(message.text, PRODUCT_TITLE_MAX, "Название")
    if not valid:
        await message.answer(title)
        return
    await state.update_data(title=title)


    await message.answer(
        "📸 Отправьте фотографию товара\n\n"
        "Или нажмите «Пропустить фото».",
        reply_markup=photo_menu
    )


    await state.set_state(
        AssortmentStates.photo
    )

@router.message(
    AssortmentStates.photo,
    F.text == "⏭ Пропустить фото для добавления"
)
async def skip_photo(
    message: Message,
    state: FSMContext
):

    await state.update_data(
        photo=None
    )

    await message.answer(
        "🌿 Введите состав товара:"
    )

    await state.set_state(
        AssortmentStates.composition
    )

@router.message(AssortmentStates.photo, F.photo)
async def get_photo(
    message: Message,
    state: FSMContext
):

    photo = message.photo[-1]


    await state.update_data(
        photo=photo.file_id
    )


    await message.answer(
        "🌿 Введите состав товара:"
    )


    await state.set_state(
        AssortmentStates.composition
    )

@router.message(AssortmentStates.composition, F.text)
async def get_composition(
    message: Message,
    state: FSMContext
):

    valid, composition = validate_length(
        message.text, PRODUCT_COMPOSITION_MAX, "Состав"
    )
    if not valid:
        await message.answer(composition)
        return
    await state.update_data(composition=composition)


    await message.answer(
        "📝 Введите описание товара\n\n"
        "Или нажмите «Пропустить описание».",
        reply_markup=description_menu
    )


    await state.set_state(
        AssortmentStates.description
    )

@router.message(
    AssortmentStates.description,
    F.text == "⏭ Пропустить описание"
)
async def skip_description(
    message: Message,
    state: FSMContext
):

    await state.update_data(
        description=""
    )

    await message.answer(
        "💰 Введите цену товара:"
    )

    await state.set_state(
        AssortmentStates.price
    )

@router.message(AssortmentStates.description, F.text)
async def get_description(
    message: Message,
    state: FSMContext
):

    valid, description = validate_optional_length(
        message.text, PRODUCT_DESCRIPTION_MAX, "Описание"
    )
    if not valid:
        await message.answer(description)
        return
    await state.update_data(description=description)


    await message.answer(
        "💰 Введите цену товара:"
    )


    await state.set_state(
        AssortmentStates.price
    )

@router.message(AssortmentStates.price, F.text)
async def get_price(
    message: Message,
    state: FSMContext
):
    # если введено не число 
    if not message.text.isdigit():

        await message.answer(
            "❌ Введите цену только числом.\n\n"
            "Например: 4500"
        )

        return

    # ожидаем прайс 
    await state.update_data(
        price=int(message.text)
    )

    # получаем данные 
    data = await state.get_data()

    product_preview = {
    "title": data["title"],
    "composition": data["composition"],
    "description": data.get("description"),
    "price": data["price"],
}


    caption = create_product_caption(
        product_preview,
        preview=True
    )



    if data.get("photo"):

        await message.answer_photo(
            photo=data["photo"],
            caption=caption,
            reply_markup=save_product_menu
        )

    else:

        await message.answer(
            caption,
            reply_markup=save_product_menu
        )

    await state.set_state(
        AssortmentStates.save
    )

@router.message(
    AssortmentStates.save,
    F.text == "✅ Сохранить товар"
)
async def save_product_handler(
    message: Message,
    state: FSMContext
):

    data = await state.get_data()


    result = save_product(
        category=data["category"],
        title=data["title"],
        photo=data.get("photo"),
        composition=data["composition"],
        description=data["description"],
        price=data["price"]
    )


    if result:

        await message.answer(
            "✅ Товар успешно добавлен!",
            reply_markup=admin_assortment_menu
        )
        await state.clear()

    else:

        # Не очищаем форму: все данные товара остаются в FSM для повторной
        # попытки после восстановления соединения с БД.
        await message.answer(
            "❌ Ошибка сохранения товара. Попробуйте ещё раз."
        )


@router.message(StateFilter(None), F.text == "📋 Список товаров")
async def show_products(
    message: Message,
    state: FSMContext
):

    if not is_admin(message.from_user.id):

        await message.answer(
            "⛔ Нет доступа."
        )

        return


    await message.answer(
        "Выберите категорию:",
        reply_markup=category_menu
    )

    # Состояние отделяет просмотр каталога от выбора категории при добавлении
    # товара и от одноимённых клиентских кнопок.
    await state.set_state(
        AssortmentStates.list_category
    )

@router.message(
    AssortmentStates.list_category,
    F.text.in_(
        [
            "🌹 Букеты",
            "🌿 Композиции",
            "🎈 Воздушные шары"
        ]
    )
)
async def show_category_products(
    message: Message,
    state: FSMContext
):

    category = CATEGORY_MAP.get(
        message.text
    )


    products = get_products(
        category
    )


    if not products:

        await message.answer(
            "📦 В этой категории пока нет товаров."
        )

        return


    for item in products:

        caption = create_product_caption(item, show_status=True)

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
        reply_markup=product_manage_menu
    )

    await state.set_state(
        AssortmentStates.manage
    )


@router.message(
    AssortmentStates.manage,
    F.text == "📢 Опубликовать товар",
)
async def start_publish_product(message: Message, state: FSMContext):
    """Просит ID после выбора категории и перехода к управлению списком."""
    await message.answer("📢 Введите ID товара, который нужно опубликовать:")
    await state.set_state(AssortmentStates.publish_id)


@router.message(AssortmentStates.publish_id, F.text)
async def show_publish_preview(message: Message, state: FSMContext):
    """Показывает карточку ровно в том виде, в котором её увидит клиент."""
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите положительный числовой ID товара.")
        return

    product_id = int(message.text)
    product = get_product_by_id(product_id)
    if not product:
        await message.answer(f"❌ Товар с ID #{product_id} не найден.")
        return
    if product["status"] != "draft":
        await message.answer(
            "❌ Опубликовать можно только черновик. "
            f"Текущий статус: {product['status']}."
        )
        return

    await state.update_data(publish_product_id=product_id)
    caption = create_product_caption(product, show_id=False)
    if product.get("photo"):
        await message.answer_photo(
            product["photo"], caption=caption, reply_markup=publish_confirm_menu
        )
    else:
        await message.answer(caption, reply_markup=publish_confirm_menu)
    await state.set_state(AssortmentStates.publish_confirm)


@router.message(
    AssortmentStates.publish_confirm,
    F.text == "✅ Опубликовать",
)
async def confirm_publish_product(message: Message, state: FSMContext):
    """Публикует выбранный черновик только после явного подтверждения."""
    product_id = (await state.get_data()).get("publish_product_id")
    if not product_id or not publish_product(product_id):
        await message.answer(
            "❌ Не удалось опубликовать товар. Возможно, его статус уже изменился."
        )
        return

    await state.clear()
    await message.answer(
        f"✅ Товар #{product_id} опубликован и доступен клиентам.",
        reply_markup=admin_assortment_menu,
    )


@router.message(
    AssortmentStates.manage,
    F.text == "📥 Снять с публикации",
)
async def start_unpublish_product(message: Message, state: FSMContext):
    """Запрашивает ID ошибочно опубликованного товара."""
    await message.answer(
        "📥 Введите ID товара, который нужно временно убрать у клиентов:\n\n"
        "Товар вернётся в черновики, и его можно будет исправить и опубликовать снова."
    )
    await state.set_state(AssortmentStates.unpublish_id)


@router.message(AssortmentStates.unpublish_id, F.text)
async def show_unpublish_preview(message: Message, state: FSMContext):
    """Показывает карточку перед возвратом опубликованного товара в черновики."""
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите положительный числовой ID товара.")
        return

    product_id = int(message.text)
    product = get_product_by_id(product_id)
    if not product:
        await message.answer(f"❌ Товар с ID #{product_id} не найден.")
        return
    if product["status"] != "published":
        await message.answer(
            "❌ Снять с публикации можно только свободный опубликованный товар. "
            f"Текущий статус: {product['status']}."
        )
        return

    await state.update_data(unpublish_product_id=product_id)
    caption = (
        "⚠️ Товар исчезнет из клиентского каталога и вернётся в черновики.\n\n"
        + create_product_caption(product, show_id=True)
    )
    if product.get("photo"):
        await message.answer_photo(
            product["photo"], caption=caption, reply_markup=unpublish_confirm_menu
        )
    else:
        await message.answer(caption, reply_markup=unpublish_confirm_menu)
    await state.set_state(AssortmentStates.unpublish_confirm)


@router.message(
    AssortmentStates.unpublish_confirm,
    F.text == "✅ Да, снять с публикации",
)
async def confirm_unpublish_product(message: Message, state: FSMContext):
    """Снимает товар и возвращает администратора к списку категорий."""
    product_id = (await state.get_data()).get("unpublish_product_id")
    if not product_id or not unpublish_product(product_id):
        await message.answer(
            "❌ Не удалось снять товар. Возможно, его уже зарезервировал клиент."
        )
        return

    await state.clear()
    await state.set_state(AssortmentStates.list_category)
    await message.answer(
        f"✅ Товар #{product_id} снят с публикации и возвращён в черновики.\n"
        "Выберите категорию, чтобы продолжить работу:",
        reply_markup=category_menu,
    )


@router.message(
    AssortmentStates.manage,
    F.text == "🏪 Продан в магазине",
)
async def start_offline_sale(message: Message, state: FSMContext):
    """Запускает снятие с клиентской публикации без удаления истории товара."""
    await message.answer(
        "🏪 Введите ID товара, который был продан в магазине:\n\n"
        "Он исчезнет у клиентов, но останется в административном списке."
    )
    await state.set_state(AssortmentStates.offline_sale_id)


@router.message(AssortmentStates.offline_sale_id, F.text)
async def show_offline_sale_preview(message: Message, state: FSMContext):
    """Проверяет статус и показывает карточку перед снятием с публикации."""
    if not message.text.isdigit() or int(message.text) <= 0:
        await message.answer("❌ Введите положительный числовой ID товара.")
        return

    product_id = int(message.text)
    product = get_product_by_id(product_id)
    if not product:
        await message.answer(f"❌ Товар с ID #{product_id} не найден.")
        return
    if product["status"] != "published":
        await message.answer(
            "❌ Убрать из клиентского каталога можно только опубликованный товар. "
            f"Текущий статус: {product['status']}."
        )
        return

    await state.update_data(offline_sale_product_id=product_id)
    caption = (
        "⚠️ Подтвердите продажу товара в магазине.\n\n"
        + create_product_caption(product, show_id=True)
    )
    if product.get("photo"):
        await message.answer_photo(
            product["photo"],
            caption=caption,
            reply_markup=offline_sale_confirm_menu,
        )
    else:
        await message.answer(caption, reply_markup=offline_sale_confirm_menu)
    await state.set_state(AssortmentStates.offline_sale_confirm)


@router.message(
    AssortmentStates.offline_sale_confirm,
    F.text == "✅ Да, убрать из каталога",
)
async def confirm_offline_sale(message: Message, state: FSMContext):
    """Фиксирует офлайн-продажу и возвращает администратора к категориям."""
    product_id = (await state.get_data()).get("offline_sale_product_id")
    if not product_id or not mark_product_sold_offline(product_id):
        await message.answer(
            "❌ Не удалось убрать товар. Возможно, его уже заказал клиент."
        )
        return

    # Не очищаем сценарий до состояния None: сразу возвращаем администратора
    # в защищённый FSM-шаг выбора категории списка товаров.
    await state.clear()
    await state.set_state(AssortmentStates.list_category)
    await message.answer(
        f"✅ Товар #{product_id} убран из клиентского ассортимента.\n"
        "Он сохранён в истории со статусом «продан».",
        reply_markup=category_menu,
    )

@router.message(
    AssortmentStates.manage,
    F.text == "🗑 Удалить товар"
)
async def start_delete_product(
    message: Message,
    state: FSMContext
):

    if not is_admin(message.from_user.id):

        await message.answer(
            "⛔ Нет доступа."
        )

        return


    await message.answer(
        "🗑 Удаление товара\n\n"
        "Введите ID товара:"
    )


    await state.set_state(
        AssortmentStates.delete_id
    )

@router.message(AssortmentStates.delete_id, F.text)
async def process_delete_product(
    message: Message,
    state: FSMContext
):
    """
    Получение ID товара и подготовка безопасного удаления.
    """

    # Проверяем, что сообщение содержит текст
    if not message.text:

        await message.answer(
            "❌ Введите ID товара числом."
        )

        return


    # Проверяем, что введены только цифры
    if not message.text.isdigit():

        await message.answer(
            "❌ ID товара должен быть числом.\n\n"
            "Например: 1"
        )

        return


    product_id = int(message.text)


    # Защита от некорректных значений
    if product_id <= 0:

        await message.answer(
            "❌ ID товара должен быть больше 0."
        )

        return


    # Получаем товар из базы
    product = get_product_by_id(
        product_id
    )


    # Если такого товара нет
    if not product:

        await message.answer(
            f"❌ Товар с ID #{product_id} не найден.\n\n"
            "Проверьте номер и попробуйте снова."
        )

        # состояние оставляем,
        # чтобы можно было повторить ввод ID
        return

    if product["status"] != "draft":
        await message.answer(
            "❌ Физически удалить можно только черновик.\n\n"
            "Если опубликованный товар купили в магазине, вернитесь назад и "
            "выберите «🏪 Продан в магазине» — карточка сохранится в истории."
        )
        return


    # Сохраняем ID товара для дальнейшего удаления
    await state.update_data(
        delete_product_id=product_id
    )


    caption = (
        "⚠️ Вы действительно хотите удалить товар?\n\n"
        +
        create_product_caption(product)
    )


    # Если есть фотография — показываем карточку с фото
    if product["photo"]:

        await message.answer_photo(
            photo=product["photo"],
            caption=caption,
            reply_markup=delete_confirm_menu
        )

    else:

        await message.answer(
            caption,
            reply_markup=delete_confirm_menu
        )


    # Переходим к подтверждению удаления
    await state.set_state(
        AssortmentStates.confirm_delete
    )

@router.message(
    AssortmentStates.confirm_delete,
    F.text == "✅ Да, удалить"
)
async def confirm_delete_product(
    message: Message,
    state: FSMContext
):

    data = await state.get_data()

    product_id = data.get(
        "delete_product_id"
    )


    result = delete_product(
        product_id
    )


    if result:
        await state.clear()
        await state.set_state(AssortmentStates.list_category)
        await message.answer(
            f"✅ Товар #{product_id} удалён. Выберите следующую категорию:",
            reply_markup=category_menu
        )

    else:
        await message.answer(
            "❌ Ошибка удаления. Товар мог быть зарезервирован или уже продан."
        )



@router.message(
    AssortmentStates.manage,
    F.text == "✏️ Изменить товар"
)
async def start_edit_product(
    message: Message,
    state: FSMContext
):

    if not is_admin(message.from_user.id):
        await message.answer(
            "⛔ Нет доступа."
        )
        return


    await message.answer(
        "✏️ Изменение товара\n\n"
        "Введите ID товара:"
    )


    await state.set_state(
        AssortmentStates.edit_id
    )

@router.message(AssortmentStates.edit_id, F.text)
async def get_edit_product_id(
    message: Message,
    state: FSMContext
):

    if not message.text.isdigit():

        await message.answer(
            "❌ Введите число."
        )

        return


    product_id = int(message.text)


    product = get_product_by_id(
        product_id
    )


    if not product:

        await message.answer(
            "❌ Товар не найден."
        )

        await state.clear()

        return


    await state.update_data(
        edit_product_id=product_id
    )


    caption = (
        "✏️ Выбран товар:\n\n"
        +
        create_product_caption(product)
        +
        "\n\nЧто хотите изменить?"
    )

    # выбираем меню изменения по заполненности товара

    if not product["photo"] and not product["description"]:

        edit_keyboard = edit_product_menu_without_all


    elif not product["photo"]:

        edit_keyboard = edit_product_menu_without_photo


    elif not product["description"]:

        edit_keyboard = edit_product_menu_without_description


    else:

        edit_keyboard = edit_product_menu
        
    await message.answer(
        caption,
        reply_markup=edit_keyboard
    )

    await state.set_state(
        AssortmentStates.edit_menu
    )

@router.message(
    AssortmentStates.edit_menu,
    F.text == "📌 Название"
)
async def edit_title_start(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "Введите новое название:"
    )

    await state.set_state(
        AssortmentStates.edit_title
    )

@router.message(AssortmentStates.edit_title, F.text)
async def edit_title(
    message: Message,
    state: FSMContext
):

    valid, title = validate_length(message.text, PRODUCT_TITLE_MAX, "Название")
    if not valid:
        await message.answer(title)
        return
    data = await state.get_data()


    updated = update_product_field(
        data["edit_product_id"],
        "title",
        title
    )

    await _finish_product_update(
        message, state, updated, "✅ Название изменено."
    )

@router.message(
    AssortmentStates.edit_menu,
    F.text == "🌿 Состав"
)
async def edit_composition_start(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "Введите новый состав:"
    )

    await state.set_state(
        AssortmentStates.edit_composition
    )

@router.message(AssortmentStates.edit_composition, F.text)
async def edit_composition(
    message: Message,
    state: FSMContext
):

    valid, composition = validate_length(
        message.text, PRODUCT_COMPOSITION_MAX, "Состав"
    )
    if not valid:
        await message.answer(composition)
        return
    data = await state.get_data()

    updated = update_product_field(
        data["edit_product_id"],
        "composition",
        composition
    )

    await _finish_product_update(
        message, state, updated, "✅ Состав изменен."
    )

@router.message(
    AssortmentStates.edit_menu,
    F.text == "📝 Описание"
)
async def edit_description_start(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "Введите новое описание:"
    )

    await state.set_state(
        AssortmentStates.edit_description
    )

@router.message(AssortmentStates.edit_description, F.text)
async def edit_description(
    message: Message,
    state: FSMContext
):

    valid, description = validate_optional_length(
        message.text, PRODUCT_DESCRIPTION_MAX, "Описание"
    )
    if not valid:
        await message.answer(description)
        return
    data = await state.get_data()

    updated = update_product_field(
        data["edit_product_id"],
        "description",
        description
    )

    await _finish_product_update(
        message, state, updated, "✅ Описание изменено."
    )

@router.message(
    AssortmentStates.edit_menu,
    F.text == "💰 Цена"
)
async def edit_price_start(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "Введите новую цену:"
    )

    await state.set_state(
        AssortmentStates.edit_price
    )

@router.message(AssortmentStates.edit_price, F.text)
async def edit_price(
    message: Message,
    state: FSMContext
):

    if not message.text.isdigit():

        await message.answer(
            "Введите цену числом."
        )

        return


    data = await state.get_data()


    updated = update_product_field(
        data["edit_product_id"],
        "price",
        int(message.text)
    )

    await _finish_product_update(
        message, state, updated, "✅ Цена изменена."
    )

@router.message(
    AssortmentStates.edit_menu,
    F.text == "📸 Фото"
)
async def edit_photo_start(
    message: Message,
    state: FSMContext
):

    await message.answer(
        "📸 Отправьте новую фотографию товара."
    )


    await state.set_state(
        AssortmentStates.edit_photo
    )

@router.message(
    AssortmentStates.edit_photo,
    F.photo
)
async def edit_photo(
    message: Message,
    state: FSMContext
):

    photo = message.photo[-1]


    data = await state.get_data()


    result = update_product_field(
        data["edit_product_id"],
        "photo",
        photo.file_id
    )


    await _finish_product_update(
        message, state, result, "✅ Фотография товара изменена."
    )


@router.message(StateFilter(AssortmentStates), ~F.text)
async def assortment_message_has_wrong_type(message: Message):
    """Не передаёт нетекстовый контент строковым обработчикам формы."""
    # Фото товара принимают отдельные обработчики с F.photo выше. Если ни один
    # из них не подошёл, сохраняем FSM-состояние и объясняем ожидаемый формат.
    await message.answer(
        "✍️ Отправьте текст или фотографию, если она запрошена на этом шаге."
    )

