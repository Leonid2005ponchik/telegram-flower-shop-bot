import logging
import secrets
import sqlite3
import string
from datetime import date, datetime

from app.database.db import get_connection
from app.services.profile_service_db import get_profiles_for_reminders


logger = logging.getLogger(__name__)
PROMO_ALPHABET = string.ascii_uppercase + string.digits


def _new_code(year: int) -> str:
    """Создаёт читаемый код, обязательно содержащий название «Ромашки»."""
    suffix = "".join(secrets.choice(PROMO_ALPHABET) for _ in range(6))
    return f"Ромашки-{year}-{suffix}"


def get_or_create_birthday_promo(user_id: int, year: int) -> str | None:
    """Атомарно возвращает один постоянный birthday-промокод на указанный год."""
    connection = None
    try:
        connection = get_connection()
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """SELECT code FROM birthday_promocodes
            WHERE user_id = ? AND promo_year = ?""",
            (user_id, year),
        ).fetchone()
        if row:
            connection.commit()
            return row[0]

        # Коллизия кода практически невозможна, но UNIQUE(code) всё равно
        # проверяет её на уровне БД. Повторяем генерацию несколько раз.
        for _ in range(5):
            code = _new_code(year)
            try:
                connection.execute(
                    """INSERT INTO birthday_promocodes
                    (user_id, promo_year, code, created_at)
                    VALUES (?, ?, ?, ?)""",
                    (user_id, year, code, datetime.now().isoformat()),
                )
                connection.commit()
                return code
            except sqlite3.IntegrityError:
                continue
        connection.rollback()
        return None
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось получить промокод пользователя %s", user_id)
        return None
    finally:
        if connection:
            connection.close()


def _birthday_is_today(birthday: str | None, today: date) -> bool:
    if not birthday:
        return False
    try:
        value = datetime.strptime(birthday, "%d.%m.%Y").date()
    except ValueError:
        return False
    if value.month == 2 and value.day == 29 and today.month == 2:
        return today.day == (29 if _is_leap(today.year) else 28)
    return (value.month, value.day) == (today.month, today.day)


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def get_birthday_clients(today: date) -> list[dict] | None:
    """Возвращает администратору сегодняшних именинников и их постоянные коды."""
    profiles = get_profiles_for_reminders()
    if profiles is None:
        return None
    result = []
    for profile in profiles:
        if not _birthday_is_today(profile.get("birthday"), today):
            continue
        promo = get_or_create_birthday_promo(profile["user_id"], today.year)
        if promo:
            result.append({**profile, "promo_code": promo})
    return result
