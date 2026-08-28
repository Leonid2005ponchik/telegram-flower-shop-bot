NEWS_TITLE_MAX = 100
NEWS_TEXT_MAX = 700
PRODUCT_TITLE_MAX = 80
PRODUCT_COMPOSITION_MAX = 250
PRODUCT_DESCRIPTION_MAX = 250
REVIEW_TEXT_MAX = 700


def validate_length(value: str, maximum: int, field_name: str) -> tuple[bool, str]:
    """Не даёт пользовательским данным превысить лимиты Telegram-карточек."""
    cleaned = value.strip()
    if not cleaned:
        return False, f"❌ Поле «{field_name}» не может быть пустым."
    if len(cleaned) > maximum:
        return (
            False,
            f"❌ Поле «{field_name}» слишком длинное: максимум {maximum} символов, "
            f"сейчас {len(cleaned)}.",
        )
    return True, cleaned


def validate_optional_length(
    value: str, maximum: int, field_name: str
) -> tuple[bool, str]:
    cleaned = value.strip()
    if len(cleaned) > maximum:
        return (
            False,
            f"❌ Поле «{field_name}» слишком длинное: максимум {maximum} символов, "
            f"сейчас {len(cleaned)}.",
        )
    return True, cleaned
