"""Настройка Telegram ID сотрудников из переменной окружения ADMIN_IDS."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv


logger = logging.getLogger(__name__)
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"

# Модуль используется обработчиками ещё до вызова main(), поэтому проектный
# .env загружается здесь по абсолютному пути и не зависит от текущего cwd.
load_dotenv(dotenv_path=ENV_FILE)


def _parse_admin_ids(raw_value: str) -> tuple[int, ...]:
    """Преобразует `123,456` в уникальный неизменяемый набор Telegram ID."""
    admin_ids = []
    for value in raw_value.split(","):
        value = value.strip()
        if not value:
            continue
        try:
            admin_id = int(value)
        except ValueError:
            logger.warning("Некорректный ADMIN_IDS элемент пропущен: %r", value)
            continue
        if admin_id not in admin_ids:
            admin_ids.append(admin_id)
    return tuple(admin_ids)


ADMINS = _parse_admin_ids(os.getenv("ADMIN_IDS", ""))
if not ADMINS:
    logger.warning("ADMIN_IDS не задан: доступ к админ-панели отключён")


def is_admin(user_id: int) -> bool:
    """
    Проверяет, является ли пользователь сотрудником.
    """

    if user_id in ADMINS:
        return True
    # Импорт внутри функции разрывает цикл конфигурация → БД → конфигурация
    # и позволяет аварийным владельцам работать даже до init_db().
    from app.services.admin_service import is_database_admin

    return is_database_admin(user_id)


def get_admin_ids() -> tuple[int, ...]:
    """Возвращает актуальный объединённый список владельцев и добавленных админов."""
    from app.services.admin_service import get_database_admin_ids

    return tuple(dict.fromkeys((*ADMINS, *get_database_admin_ids())))


def get_florist_recipient_ids(client_id: int) -> tuple[int, ...]:
    """Возвращает сотрудников, исключая автора конкретной клиентской заявки.

    Один Telegram-аккаунт может иметь права администратора и одновременно
    проверять клиентский путь. В таком случае ему нельзя присылать кнопки
    «Взять клиента» и «Ответить клиенту» по собственной заявке.
    """
    return tuple(admin_id for admin_id in get_admin_ids() if admin_id != client_id)
