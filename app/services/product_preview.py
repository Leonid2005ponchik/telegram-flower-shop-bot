STATUS_LABELS = {
    "draft": "черновик",
    "published": "опубликован",
    "reserved": "зарезервирован",
    "sold": "продан",
}


def create_product_caption(product, preview=False, show_id=True, show_status=False):
    """
    Создание единого текста карточки товара
    """

    if preview:
        title = "📦 Предпросмотр товара"
    else:
        title = "📦 Товар"


    caption = (
        f"{title}\n\n"
        f"📌 {product['title']}\n\n"
        f"🌿 Состав:\n"
        f"{product['composition']}\n\n"
    )


    if product.get("description"):

        caption += (
            f"📝 Описание:\n"
            f"{product['description']}\n\n"
        )


    caption += (
        f"💰 Цена: {product['price']} ₽"
    )


    if show_id and product.get("id"):

        caption += (
            f"\n\n🆔 ID: #{product['id']}"
        )

    if show_status and product.get("status"):
        caption += f"\n📍 Статус: {STATUS_LABELS.get(product['status'], product['status'])}"


    return caption
