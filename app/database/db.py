import sqlite3
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class DatabaseInitializationError(RuntimeError):
    """База данных не готова, поэтому запуск приложения небезопасен."""

# Путь вычисляется от расположения этого файла, а не от директории запуска.
# parents[2] для app/database/db.py указывает на корень проекта bot_flower.
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATABASE = DATA_DIR / "bot.db"


def _ensure_column(cursor, table: str, column: str, definition: str) -> None:
    """Добавляет колонку при обновлении уже существующей SQLite-базы."""
    columns = {
        row[1]
        for row in cursor.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in columns:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def get_connection():
    """
    Получает соединение с БД. 
    Автоматически создает директорию, если её нет.
    """
    try:
        # parents=True позволяет развернуть проект в новом месте, а exist_ok=True
        # безопасно оставляет уже существующую директорию без изменений.
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        return sqlite3.connect(DATABASE)
    except (OSError, sqlite3.Error):
        # `raise` без аргумента сохраняет исходный traceback подключения.
        logger.exception("Критическая ошибка при подключении к БД %s", DATABASE)
        raise


def init_db() -> None:
    """Создаёт схему БД или останавливает запуск приложения исключением."""
    connection = None # инициализаци соединение 
    try:
        connection = get_connection() # получаем функцию обработки путей создания Бд 
        cursor = connection.cursor() # объект обращение к БД 
        
        # Создание таблицы
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                name TEXT,
                birthday TEXT,
                favorite_flowers TEXT,
                phone TEXT,
                important_dates TEXT,
                comment TEXT
            )
            """
        )
        # создание базы данных новостей 
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                text TEXT,
                photo TEXT,
                created_at TEXT
            )
            """      
        )

        # создание базы отзывы
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT,
                text TEXT,
                photo TEXT,
                created_at TEXT,
                user_id INTEGER,
                request_id INTEGER,
                rating INTEGER,
                is_published INTEGER NOT NULL DEFAULT 0
            )
            """     
        )

        # создание базы флористы 
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS florists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                description TEXT,
                photo TEXT,
                created_at TEXT
            )
            """     
        )

        # создание базы фото магазинов
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS shop_photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                photo TEXT,
                description TEXT,
                created_at TEXT
            )
            """     
        )
        # все те, кто заходил в бота когда либо 
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                created_at TEXT
            )
            """
        )
        # таблица товаров
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS assortment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                photo TEXT,
                composition TEXT,
                description TEXT,
                price INTEGER,
                created_at TEXT,
                status TEXT NOT NULL DEFAULT 'draft',
                published_at TEXT,
                reserved_by INTEGER,
                reserved_request_id INTEGER,
                reserved_at TEXT,
                sold_at TEXT
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS florist_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                admin_id INTEGER,
                status TEXT DEFAULT 'new',
                created_at TEXT,
                request_type TEXT NOT NULL DEFAULT 'consultation',
                product_id INTEGER,
                notified_at TEXT,
                resolution TEXT,
                closed_at TEXT,
                extras TEXT,
                delivered_at TEXT,
                client_message TEXT,
                source_chat_id INTEGER,
                source_message_id INTEGER,
                delivery_details TEXT,
                related_request_id INTEGER

            )
            """
        )

        # Уникальный reminder_key не позволяет повторно отправить одно и то же
        # напоминание после перезапуска бота или повторной команды /start.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reminder_deliveries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                reminder_key TEXT NOT NULL,
                sent_at TEXT NOT NULL,
                UNIQUE(user_id, reminder_key)
            )
            """
        )

        # Промокод создаётся один раз на год и одинаково отображается клиенту
        # и администраторам. UNIQUE защищает от двух кодов при параллельном запуске.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS birthday_promocodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                promo_year INTEGER NOT NULL,
                code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                UNIQUE(user_id, promo_year)
            )
            """
        )

        # Администраторы, добавленные через интерфейс, хранятся отдельно от
        # аварийных владельцев из ADMIN_IDS. Так проект управляется без .env.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_admins (
                user_id INTEGER PRIMARY KEY,
                added_by INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        # CREATE TABLE IF NOT EXISTS не меняет уже существующие таблицы.
        # Эти миграции сохраняют текущие товары и заявки при обновлении проекта.
        for column, definition in (
            ("status", "TEXT NOT NULL DEFAULT 'draft'"),
            ("published_at", "TEXT"),
            ("reserved_by", "INTEGER"),
            ("reserved_request_id", "INTEGER"),
            ("reserved_at", "TEXT"),
            ("sold_at", "TEXT"),
        ):
            _ensure_column(cursor, "assortment", column, definition)

        for column, definition in (
            ("request_type", "TEXT NOT NULL DEFAULT 'consultation'"),
            ("product_id", "INTEGER"),
            ("notified_at", "TEXT"),
            ("resolution", "TEXT"),
            ("closed_at", "TEXT"),
            ("extras", "TEXT"),
            ("delivered_at", "TEXT"),
            # Текст обращения нужен для повторной доставки флористам, если
            # первый запрос к Telegram временно завершился ошибкой.
            ("client_message", "TEXT"),
            # Идентификаторы исходного сообщения позволяют повторно переслать
            # флористу фото, видео, GIF, стикер или другой Telegram-контент.
            ("source_chat_id", "INTEGER"),
            ("source_message_id", "INTEGER"),
            ("delivery_details", "TEXT"),
            # Обращение после доставки связано с исходным заказом, но хранится
            # отдельной заявкой и не меняет историю покупки или отзыва.
            ("related_request_id", "INTEGER"),
        ):
            _ensure_column(cursor, "florist_requests", column, definition)

        for column, definition in (
            ("user_id", "INTEGER"),
            ("request_id", "INTEGER"),
            ("rating", "INTEGER"),
            ("is_published", "INTEGER NOT NULL DEFAULT 0"),
        ):
            _ensure_column(cursor, "reviews", column, definition)

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_assortment_catalog
            ON assortment(category, status)
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_florist_pending_orders
            ON florist_requests(request_type, status, notified_at)
            """
        )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_reviews_request
            ON reviews(request_id)
            WHERE request_id IS NOT NULL
            """
        )
        # Коммитим изменения, если всё прошло успешно
        connection.commit()
        logger.info("Все таблицы базы данных проверены или созданы.")
    except Exception as error:
        # DDL-команды и изменения схемы выполняются одной транзакцией. При
        # любой ошибке откатываем её, чтобы не оставить частично готовую БД.
        if connection:
            try:
                connection.rollback()
            except Exception:
                logger.exception("Не удалось откатить инициализацию БД")

        # Раньше исключение проглатывалось и бот продолжал запуск. Теперь
        # вызывающий код получает явный сигнал, что работать с БД нельзя.
        logger.exception("Не удалось инициализировать базу данных %s", DATABASE)
        raise DatabaseInitializationError(
            f"Не удалось подготовить базу данных: {DATABASE}"
        ) from error
        
    finally:
        # Этот блок выполнится ВСЕГДА, что исключает утечку соединений
        if connection:
            connection.close()
            logger.info("Соединение с БД успешно закрыто.")
