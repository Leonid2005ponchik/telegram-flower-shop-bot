import sqlite3
import logging
from datetime import datetime
from app.database.db import DATABASE

# Инициализируем локальный логер для модуля
logger = logging.getLogger(__name__)


def add_user(user_id: int) -> bool:
    """
    Безопасно добавляет нового пользователя в базу данных.
    Использует INSERT OR IGNORE, чтобы не дублировать существующих пользователей.
    Возвращает True в случае успешного выполнения, False при ошибке.
    """
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                created_at
            )
            VALUES (?, ?)
            """,
            (
                user_id,
                datetime.now().isoformat()
            )
        )

        connection.commit()
        
        # Проверяем, добавилась ли строка или запись уже существовала (IGNORE)
        if cursor.rowcount > 0:
            logger.info(f"Новый пользователь {user_id} успешно зарегистрирован в БД.")
        else:
            logger.info(f"Пользователь {user_id} уже существует в БД (пропущено).")
            
        return True

    except sqlite3.Error as e:
        logger.error(f"Ошибка SQLite при добавлении пользователя {user_id}: {e}")
        if connection:
            connection.rollback()  # Откатываем транзакцию при сбое записи
        return False

    except Exception as e:
        logger.error(f"Непредвиденная системная ошибка в add_user для {user_id}: {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        if connection:
            connection.close()
            logger.info(f"Соединение с БД закрыто после попытки добавления {user_id}.")


def get_all_users() -> list[int] | None:
    """
    Безопасно извлекает список ID всех зарегистрированных пользователей.
    Возвращает список ID, пустой список при отсутствии пользователей и None
    при ошибке чтения БД. Так рассылка различает эти два сценария.
    """
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT user_id
            FROM users
            """
        )

        users = cursor.fetchall()
        
        # Преобразуем список кортежей [(123,), (456,)] в плоский список [123, 456]
        user_ids = [user[0] for user in users]
        logger.info(f"Успешно выгружено {len(user_ids)} пользователей для рассылки.")
        return user_ids

    except sqlite3.Error as e:
        logger.error(f"Ошибка SQLite при получении списка всех пользователей: {e}")
        return None

    except Exception as e:
        logger.error(f"Непредвиденная системная ошибка в get_all_users: {e}")
        return None

    finally:
        if connection:
            connection.close()
            logger.info("Соединение с БД успешно закрыто после выгрузки пользователей.")

