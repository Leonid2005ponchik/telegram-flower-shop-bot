from datetime import datetime

from app.config import SHOP_NAME


def format_news_message(news: dict) -> str:
    """
    Красивый формат новости для клиентов.
    """

    date = ""

    if news.get("created_at"):
        try:
            date = datetime.fromisoformat(
                news["created_at"]
            ).strftime("%d.%m.%Y")

        except Exception:
            date = ""


    text = (
        f"🌸 {SHOP_NAME}\n\n"
        f"📌 {news['title']}\n\n"
        f"{news['text']}\n\n"
    )


    if date:
        text += (
            f"📅 {date}\n\n"
        )


    text += (
        "💐 Будем рады видеть вас в нашем магазине!\n"
        "🌿 Следите за новыми поступлениями"
    )


    return text
