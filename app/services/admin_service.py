import logging
import sqlite3
from contextlib import closing
from datetime import datetime

from app.database.db import get_connection


logger = logging.getLogger(__name__)


def is_database_admin(user_id: int) -> bool:
    """Проверяет администратора, добавленного через интерфейс бота."""
    try:
        with closing(get_connection()) as connection:
            return connection.execute(
                "SELECT 1 FROM bot_admins WHERE user_id = ? LIMIT 1",
                (user_id,),
            ).fetchone() is not None
    except sqlite3.OperationalError as error:
        # До init_db таблицы ещё может не быть; аварийные ADMIN_IDS при этом
        # продолжают работать и позволяют восстановить управление.
        if "no such table" not in str(error).lower():
            logger.exception("Не удалось проверить администратора %s", user_id)
        return False
    except sqlite3.Error:
        logger.exception("Не удалось проверить администратора %s", user_id)
        return False


def get_database_admin_ids() -> list[int]:
    try:
        with closing(get_connection()) as connection:
            return [
                row[0]
                for row in connection.execute(
                    "SELECT user_id FROM bot_admins ORDER BY created_at"
                ).fetchall()
            ]
    except sqlite3.Error:
        logger.exception("Не удалось получить администраторов из БД")
        return []


def add_database_admin(user_id: int, added_by: int) -> bool:
    """Добавляет администратора без изменения .env и исходного кода."""
    try:
        with closing(get_connection()) as connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO bot_admins
                (user_id, added_by, created_at) VALUES (?, ?, ?)""",
                (user_id, added_by, datetime.now().isoformat()),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось добавить администратора %s", user_id)
        return False
