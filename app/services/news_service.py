import sqlite3
import logging
from datetime import datetime
from app.database.db import DATABASE
from app.validator.content import NEWS_TEXT_MAX, NEWS_TITLE_MAX

# Настраиваем локальный логер для этого модуля
logger = logging.getLogger(__name__)


def save_news(title: str, text: str, photo: str) -> bool:
    """
    Безопасно сохраняет новость в базу данных.
    Возвращает True в случае успеха, False при любой ошибке.
    """
    if not title.strip() or not text.strip():
        return False
    if len(title.strip()) > NEWS_TITLE_MAX or len(text.strip()) > NEWS_TEXT_MAX:
        return False
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        cursor = connection.cursor()


        # Выполняем вставку данных
        cursor.execute(
            """
            INSERT INTO news (
                title,
                text,
                photo,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                title,
                text,
                photo,
                datetime.now().isoformat()  # Сохраняем дату в стандарте ISO (строка)
            )
        )

        connection.commit()
        logger.info(f"Новость '{title}' успешно сохранена в базу данных.")
        return True

    except sqlite3.Error as e:
        # Перехватываем специфичные ошибки SQLite (проблемы с таблицей, файлом БД, блокировками)
        logger.error(f"Ошибка SQLite при сохранении новости '{title}': {e}")
        if connection:
            connection.rollback()  # Откатываем транзакцию, чтобы не ломать БД
        return False

    except Exception as e:
        # Перехватываем любые другие системные ошибки (например, сбои при получении времени)
        logger.error(f"Непредвиденная ошибка при сохранении новости '{title}': {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        # Этот блок сработает ВСЕГДА, гарантируя закрытие коннекта
        if connection:
            connection.close()
            logger.info("Соединение с БД успешно закрыто после попытки сохранения новости.")



def get_news(limit: int = 25) -> list[dict] | None:
    """
    Безопасно получает последние новости из базы данных.
    Возвращает список словарей с новостями или None в случае ошибки.
    """
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        
        # Настройка row_factory превращает результат из кортежей в объекты, 
        # к полям которых можно обращаться по именам колонок (как к словарям)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        # Выбираем новости, сортируя от самых новых к старым
        cursor.execute(
            """
            SELECT id, title, text, photo, created_at
            FROM news
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )

        rows = cursor.fetchall()
        
        # Преобразуем каждую строку sqlite3.Row в обычный Python-словарь
        news_list = [dict(row) for row in rows]
        logger.info(f"Успешно получено {len(news_list)} новостей из базы данных.")
        return news_list

    except sqlite3.Error as e:
        # Перехватываем специфичные ошибки SQLite (нет таблицы, файл недоступен и т.д.)
        logger.error(f"Ошибка SQLite при получении списка новостей: {e}")
        return None

    except Exception as e:
        # Перехватываем любые другие непредвиденные системные ошибки
        logger.error(f"Непредвиденная ошибка в функции get_news: {e}")
        return None

    finally:
        # Блок гарантирует закрытие соединения при любом исходе
        if connection:
            connection.close()
            logger.info("Соединение с БД успешно закрыто после чтения новостей.")


def delete_news(news_id: int) -> bool:
    """
    Безопасно удаляет новость из базы данных по её ID.
    Возвращает True, если новость была успешно удалена, и False, если ID не найден или произошла ошибка.
    """
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        cursor = connection.cursor()

        # Выполняем SQL-запрос на удаление
        cursor.execute(
            """
            DELETE FROM news
            WHERE id = ?
            """,
            (news_id,)
        )

        # Фиксируем изменения в базе данных
        connection.commit()

        # Проверяем, сколько строк было затронуто. 
        # Если cursor.rowcount > 0, значит новость с таким ID существовала и успешно удалена.
        was_deleted = cursor.rowcount > 0
        if was_deleted:
            logger.info(f"Новость с ID {news_id} успешно удалена из БД.")
        else:
            logger.warning(f"Попытка удаления новости с ID {news_id}: запись не найдена.")
            
        return was_deleted

    except sqlite3.Error as e:
        # Перехватываем специфичные ошибки SQLite (блокировки файла, синтаксис запроса)
        logger.error(f"Ошибка SQLite при удалении новости {news_id}: {e}")
        if connection:
            connection.rollback()  # Откатываем транзакцию для предотвращения блокировок
        return False

    except Exception as e:
        # Перехватываем любые другие непредвиденные системные сбои
        logger.error(f"Непредвиденная системная ошибка в функции delete_news для ID {news_id}: {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        # Блок гарантирует закрытие соединения при любом исходе
        if connection:
            connection.close()
            logger.info(f"Соединение с БД успешно закрыто после попытки удаления новости {news_id}.")




def get_news_by_id(news_id: int) -> dict | None:
    """
    Безопасно получает одну новость из базы данных по её ID.
    Возвращает словарь с данными новости или None, если новость не найдена или произошла ошибка.
    """
    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        # Настройка row_factory позволяет обращаться к полям по именам колонок
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        # Выполняем SQL-запрос для поиска конкретной новости
        cursor.execute(
            """
            SELECT id, title, text, photo, created_at
            FROM news
            WHERE id = ?
            """,
            (news_id,)
        )

        row = cursor.fetchone()

        if row:
            logger.info(f"Новость с ID {news_id} успешно найдена в базе данных.")
            return dict(row)

        logger.info(f"Новость с ID {news_id} не найдена в базе данных.")
        return None

    except sqlite3.Error as e:
        # Перехватываем специфичные ошибки SQLite (проблемы с файлом БД, блокировки)
        logger.error(f"Ошибка SQLite при получении новости с ID {news_id}: {e}")
        return None

    except Exception as e:
        # Перехватываем любые другие непредвиденные системные сбои (ошибки типов, нехватка памяти)
        logger.error(f"Непредвиденная системная ошибка в функции get_news_by_id для ID {news_id}: {e}")
        return None

    finally:
        # Блок гарантирует закрытие соединения при любом исходе
        if connection:
            connection.close()
            logger.info(f"Соединение с БД успешно закрыто после запроса новости {news_id}.")




def update_news(news_id: int, field: str, value: str) -> bool:
    """
    Безопасно обновляет одно конкретное поле новости по её ID.
    Возвращает True в случае успешного обновления, False — при ошибке или если ID не найден.
    """
    # Множество строго разрешенных полей для защиты от SQL-инъекций
    allowed_fields = {"title", "text", "photo"}

    # Защита от некорректных аргументов и SQL-инъекций
    if field not in allowed_fields:
        logger.error(f"Попытка изменить запрещенное или несуществующее поле: '{field}' в новости {news_id}")
        return False
    if field == "title" and (not value.strip() or len(value.strip()) > NEWS_TITLE_MAX):
        return False
    if field == "text" and (not value.strip() or len(value.strip()) > NEWS_TEXT_MAX):
        return False

    connection = None
    try:
        connection = sqlite3.connect(DATABASE)
        cursor = connection.cursor()

        # Безопасная динамическая подстановка имени столбца (уже проверено через allowed_fields)
        cursor.execute(
            f"""
            UPDATE news
            SET {field} = ?
            WHERE id = ?
            """,
            (value, news_id)
        )

        connection.commit()

        # Проверяем, была ли изменена хотя бы одна строка
        was_updated = cursor.rowcount > 0
        if was_updated:
            logger.info(f"Поле '{field}' успешно обновлено для новости с ID {news_id}.")
        else:
            logger.warning(f"Попытка обновления новости {news_id}: запись с таким ID не найдена.")

        return was_updated

    except sqlite3.Error as e:
        # Перехват специфичных ошибок базы данных (блокировки, синтаксис, сбои файлов)
        logger.error(f"Ошибка SQLite при обновлении поля '{field}' в новости {news_id}: {e}")
        if connection:
            connection.rollback()  # Откатываем изменения во избежание блокировок БД
        return False

    except Exception as e:
        # Перехват любых других непредвиденных системных сбоев Python/ОС
        logger.error(f"Непредвиденная системная ошибка в функции update_news для ID {news_id}: {e}")
        if connection:
            connection.rollback()
        return False

    finally:
        # Гарантированное закрытие соединения при любом исходе
        if connection:
            connection.close()
            logger.info(f"Соединение с БД успешно закрыто после попытки обновления новости {news_id}.")
