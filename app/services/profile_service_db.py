import sqlite3
import logging
from app.database.db import get_connection
from datetime import datetime

# Настройка логирования (если не настроено в main.py)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - %(message)s')
logger = logging.getLogger(__name__)


def save_profile(user_id: int, profile: dict) -> bool:
    """
    Безопасно сохраняет или обновляет профиль пользователя в БД.
    Возвращает True в случае успеха, False при ошибке.
    """
    connection = None # инициализация соединения 
    try:
        connection = get_connection() # получаем функцию 
        cursor = connection.cursor() # объект обращения 

        cursor.execute(
            """
            INSERT OR REPLACE INTO profiles
            (
                user_id,
                name,
                birthday,
                favorite_flowers,
                phone,
                important_dates,
                comment
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                profile.get("name"),
                profile.get("birthday"),
                profile.get("favorite_flowers"),
                profile.get("phone"),
                profile.get("important_dates"),
                profile.get("comment"),
            )
        )

        connection.commit() # коммитим, если все хорошо 
        logging.info(f"Профиль пользователя {user_id} успешно сохранен/обновлен.")
        return True

    except sqlite3.Error as e:
        logging.error(f"Ошибка SQLite при сохранении профиля пользователя {user_id}: {e}")
        if connection:
            connection.rollback()  # Откатываем изменения, если запись прервалась
        return False

    except Exception as e:
        logging.error(f"Непредвиденная ошибка при сохранении профиля {user_id}: {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        if connection:
            connection.close() # закрываем соединение с БД 
            logging.info(f"Соединение с БД закрыто после обработки профиля {user_id}.")







def get_profile(user_id: int) -> dict | None:
    """
    Безопасно получает профиль пользователя из базы данных.
    Возвращает словарь с данными профиля или None, если профиль не найден.
    """
    connection = None # инициализация подключения 
    try:
        connection = get_connection() # получаем подключение 
        cursor = connection.cursor() # объект обращения 
        # вибираем данные 
        cursor.execute(
            """
            SELECT
                name,
                birthday,
                favorite_flowers,
                phone,
                important_dates,
                comment
            FROM profiles
            WHERE user_id = ?
            """,
            (user_id,)
        )
        # получаем данные 
        result = cursor.fetchone()
        # обрабатываем ошибки 
        if not result:
            logger.info(f"Профиль для пользователя {user_id} не найден в БД.")
            return None

        # Возвращаем структурированный словарь, если запись найдена
        return {
            "name": result[0],
            "birthday": result[1],
            "favorite_flowers": result[2],
            "phone": result[3],
            "important_dates": result[4],
            "comment": result[5]
        }

    except sqlite3.Error as e:
        logger.error(f"Ошибка SQLite при получении профиля {user_id}: {e}")
        return None

    except Exception as e:
        logger.error(f"Непредвиденная ошибка в get_profile для {user_id}: {e}")
        return None

    finally:
        if connection:
            connection.close()
            logger.info(f"Соединение с БД закрыто после запроса профиля {user_id}.")






def profile_exists(user_id: int) -> bool:
    """
    Безопасно проверяет наличие профиля пользователя в базе данных.
    Возвращает True, если профиль существует, и False в противном случае или при ошибке.
    """
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT 1 
            FROM profiles 
            WHERE user_id = ? 
            LIMIT 1
            """,
            (user_id,)
        )

        result = cursor.fetchone()
        
        # Если запись найдена, result не будет None
        exists = result is not None
        logger.info(f"Проверка профиля {user_id}: {'существует' if exists else 'не найден'}")
        return exists

    except sqlite3.Error as e:
        logger.error(f"Ошибка SQLite при проверке профиля {user_id}: {e}")
        return False

    except Exception as e:
        logger.error(f"Непредвиденная ошибка в profile_exists для {user_id}: {e}")
        return False

    finally:
        if connection:
            connection.close()
            logger.info(f"Соединение с БД закрыто после проверки профиля {user_id}.")






def update_profile_field(user_id: int, field: str, value: str) -> bool:
    """
    Безопасно обновляет одно конкретное поле в профиле пользователя.
    Возвращает True в случае успешного обновления, False — при любой ошибке.
    """
    # Список строго разрешенных полей для защиты от SQL-инъекций
    allowed_fields = {
        "name",
        "birthday",
        "favorite_flowers",
        "phone",
        "important_dates",
        "comment"
    }

    # Защита на уровне бизнес-логики: проверка имени поля
    if field not in allowed_fields:
        logger.error(f"Попытка обновить запрещенное или несуществующее поле: '{field}' у пользователя {user_id}")
        return False

    connection = None # инициализация подключения 
    try:
        connection = get_connection() # подключение к БД 
        cursor = connection.cursor() # объект обращения 

        # Значение и ID передаются через кортеж параметров (?, ?) для защиты данных
        cursor.execute(
            f"""
            UPDATE profiles
            SET {field} = ?
            WHERE user_id = ?
            """,
            (value, user_id)
        )

        was_updated = cursor.rowcount > 0
        connection.commit() # коммитим, если все хорошо

        # Успех означает не только отсутствие исключения, но и реальное
        # существование строки профиля, которую обновил SQL-запрос.
        if was_updated:
            logger.info(f"Поле '{field}' успешно обновлено для пользователя {user_id}.")
        else:
            logger.warning(f"Профиль пользователя {user_id} не найден для обновления поля '{field}'.")
        return was_updated

    except sqlite3.Error as e:
        # Перехват специфичных ошибок базы данных (блокировки, синтаксис, проблемы с файлом БД)
        logger.error(f"Ошибка SQLite при обновлении поля '{field}' для {user_id}: {e}")
        if connection:
            connection.rollback() # Откатываем транзакцию, чтобы не заблокировать БД
        return False

    except Exception as e:
        # Перехват любых других непредвиденных ошибок (проблемы с памятью, типами данных, ОС)
        logger.error(f"Непредвиденная системная ошибка в update_profile_field для {user_id}: {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        # 4. Гарантированное закрытие соединения при любом исходе
        if connection:
            connection.close()
            logger.info(f"Соединение с БД закрыто после попытки обновления поля '{field}' для {user_id}.")


def get_profiles_for_reminders() -> list[dict] | None:
    """Возвращает профили с датами или None при ошибке чтения БД."""
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT user_id, name, birthday, important_dates
            FROM profiles
            WHERE birthday IS NOT NULL OR important_dates IS NOT NULL
            """
        )
        return [
            {
                "user_id": row[0],
                "name": row[1],
                "birthday": row[2],
                "important_dates": row[3],
            }
            for row in cursor.fetchall()
        ]
    except Exception:
        logger.exception("Не удалось получить профили для напоминаний")
        return None
    finally:
        if connection:
            connection.close()


def claim_reminder(user_id: int, reminder_key: str) -> bool:
    """Атомарно резервирует ещё не отправленное напоминание."""
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT OR IGNORE INTO reminder_deliveries
                (user_id, reminder_key, sent_at)
            VALUES (?, ?, ?)
            """,
            (user_id, reminder_key, datetime.now().isoformat()),
        )
        connection.commit()
        return cursor.rowcount > 0
    except Exception:
        if connection:
            connection.rollback()
        logger.exception(
            "Не удалось зарезервировать напоминание %s для пользователя %s",
            reminder_key,
            user_id,
        )
        return False
    finally:
        if connection:
            connection.close()


def release_reminder(user_id: int, reminder_key: str) -> None:
    """Освобождает резерв после ошибки Telegram, чтобы разрешить повтор."""
    connection = None
    try:
        connection = get_connection()
        connection.execute(
            """
            DELETE FROM reminder_deliveries
            WHERE user_id = ? AND reminder_key = ?
            """,
            (user_id, reminder_key),
        )
        connection.commit()
    except Exception:
        if connection:
            connection.rollback()
        logger.exception(
            "Не удалось освободить напоминание %s для пользователя %s",
            reminder_key,
            user_id,
        )
    finally:
        if connection:
            connection.close()


