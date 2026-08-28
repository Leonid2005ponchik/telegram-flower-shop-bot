import re # работа со знаками 
from datetime import datetime # для работы со временем 


NAME_PATTERN = re.compile(r"^[А-Яа-яЁёA-Za-z\s-]{2,30}$") # патерны 


def validate_name(name: str) -> tuple[bool, str]:
    """
    Проверяет корректность имени.

    Возвращает:
        (True, очищенное_имя)
        (False, сообщение_об_ошибке)
    """
    # переводим без пробелов 
    name = name.strip()
    # проверка на пустое имя 
    if not name:
        return False, "❌ Имя не может быть пустым. Попробуйте ещё раз."
    # проверка на паттерны 
    if not NAME_PATTERN.fullmatch(name):
        return (
            False,
            "❌ Имя может содержать только буквы, пробел и дефис. Попробуйте ещё раз."
        )

    return True, name


# паттерны для ввода номера телефона 
PHONE_PATTERN = re.compile(
    r"^\+?[0-9]{10,15}$"
)


def validate_phone(phone: str) -> tuple[bool, str]:
    """
    Проверяет номер телефона.
    
    Возвращает:
        (True, нормализованный номер)
        (False, сообщение ошибки)
    """
    # убираем пробелы 
    phone = phone.strip()

    # убираем пробелы, скобки и дефисы
    phone = (
        phone
        .replace(" ", "")
        .replace("-", "")
        .replace("(", "")
        .replace(")", "")
    )

    if not phone:
        return False, "❌ Номер телефона не может быть пустым. Попробуйте ещё раз."
    
    if not PHONE_PATTERN.fullmatch(phone):
        return (
            False,
            "❌ Некорректный номер телефона. Попробуйте ещё раз.\n"
            "Пример: +79991234567"
        )

    return True, phone

def validate_birth_date(birth_date: str) -> tuple[bool, str]:
    """
    Проверяет дату рождения.

    Формат:
    ДД.ММ.ГГГГ

    Возвращает:
        (True, дата)
        (False, сообщение ошибки)
    """

    birth_date = birth_date.strip()

    try:
        date = datetime.strptime(
            birth_date,
            "%d.%m.%Y"
        )

    except ValueError:
        return (
            False,
            "❌ Неверный формат даты рождения. Попробуйте ещё раз.\n"
            "Введите дату в формате: 15.08.2002"
        )

    # Проверяем, что дата не из будущего
    if date.date() > datetime.today().date():
        return (
            False,
            "❌ Дата рождения не может быть в будущем. Попробуйте ещё раз."
        )

    return True, birth_date

def validate_important_dates(dates: str) -> tuple[bool, str]:
    """
    Проверяет важные даты.

    Пока принимаем свободный текст.
    """

    dates = dates.strip()

    if not dates:
        return (
            False,
            "❌ Поле не может быть пустым. Попробуйте ещё раз.\n"
            "Введите дату или нажмите «⏭️ Пропустить»."
        )

    # Импорт внутри функции не создаёт лишнюю зависимость при обычной проверке
    # имени/телефона и использует тот же parser, что ежедневные напоминания.
    from app.services.reminder_service import parse_important_dates

    if not parse_important_dates(dates):
        return (
            False,
            "❌ Не удалось распознать дату. Используйте формат:\n"
            "Название события — ДД.ММ\n"
            "Например: День рождения мамы — 15.04",
        )

    return True, dates
