def show_value(value):
    """
    Красивый вывод пустых значений
    """

    return value if value else "-"



def format_profile(profile: dict, title="🎉 Профиль успешно заполнен!") -> str:
    """
    Формирует сообщение профиля для пользователя
    """

    return (
        f"{title}\n\n"
        f"👤 Имя: {show_value(profile.get('name'))}\n"
        f"🎂 День рождения: {show_value(profile.get('birthday'))}\n"
        f"🌸 Любимые и нелюбимые цветы: {show_value(profile.get('favorite_flowers'))}\n"
        f"📞 Телефон: {show_value(profile.get('phone'))}\n"
        f"📅 Важные даты: {show_value(profile.get('important_dates'))}\n"
        f"💬 Комментарий: {show_value(profile.get('comment'))}"
    )

def format_profile_end(profile: dict) -> str:
    """
    Формирует сообщение профиля для пользователя
    """

    return (
        f"👤 Имя: {show_value(profile.get('name'))}\n"
        f"🎂 День рождения: {show_value(profile.get('birthday'))}\n"
        f"🌸 Любимые и нелюбимые цветы: {show_value(profile.get('favorite_flowers'))}\n"
        f"📞 Телефон: {show_value(profile.get('phone'))}\n"
        f"📅 Важные даты: {show_value(profile.get('important_dates'))}\n"
        f"💬 Комментарий: {show_value(profile.get('comment'))}"
    )

def birthday_message(profile: dict) -> str:
    """
    Формирует поздравление
    """

    name = profile.get("name") or "дорогой клиент"


    return (
        f"🎂 {name}, поздравляем вас с днём рождения!\n\n"
        "Желаем счастья, вдохновения и "
        "много красивых моментов 🌸\n\n"
        "Пусть каждый день будет наполнен "
        "цветами и приятными эмоциями 💐\n\n"
        f"Специально для вас, {name}, мы подготовили подарок:\n\n"
        "сегодня вы можете прийти в наш магазин и получить бесплатную "
        "цветочную композицию. 🌸"
    )

