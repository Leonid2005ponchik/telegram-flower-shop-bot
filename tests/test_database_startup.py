import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

import main as bot_main
import run_dev
from app.database import db


class DatabaseInitializationTests(unittest.TestCase):
    def test_project_paths_do_not_depend_on_current_working_directory(self):
        project_root = Path(__file__).resolve().parents[1]
        original_cwd = Path.cwd()

        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                os.chdir(temp_dir)
                self.assertEqual(db.DATABASE, project_root / "data" / "bot.db")
                self.assertEqual(bot_main.ENV_FILE, project_root / ".env")
                self.assertEqual(run_dev.PROJECT_DIR, project_root)
            finally:
                os.chdir(original_cwd)

    def test_schema_error_is_rolled_back_and_propagated(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        original_error = sqlite3.OperationalError("schema is read-only")
        cursor.execute.side_effect = original_error

        with (
            patch.object(db, "get_connection", return_value=connection),
            self.assertRaises(db.DatabaseInitializationError) as raised,
        ):
            db.init_db()

        # Ошибка не проглатывается, но исходная причина остаётся доступной
        # через exception chaining для полноценной диагностики.
        self.assertIs(raised.exception.__cause__, original_error)
        connection.rollback.assert_called_once_with()
        connection.commit.assert_not_called()
        connection.close.assert_called_once_with()

    def test_successful_initialization_creates_complete_schema(self):
        expected_tables = {
            "profiles",
            "news",
            "reviews",
            "florists",
            "shop_photos",
            "users",
            "assortment",
            "florist_requests",
            "reminder_deliveries",
            "birthday_promocodes",
            "bot_admins",
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            database = data_dir / "startup_test.db"
            with (
                patch.object(db, "DATA_DIR", data_dir),
                patch.object(db, "DATABASE", database),
            ):
                db.init_db()

            # sqlite3.Connection.__exit__ завершает транзакцию, но сам файл не
            # закрывает. closing нужен, чтобы Windows освободила временную БД.
            with closing(sqlite3.connect(database)) as connection:
                rows = connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()

        created_tables = {name for (name,) in rows}
        self.assertTrue(expected_tables.issubset(created_tables))

    def test_legacy_database_is_migrated_without_losing_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            database = data_dir / "legacy.db"
            with closing(sqlite3.connect(database)) as connection:
                connection.execute(
                    """CREATE TABLE assortment (
                    id INTEGER PRIMARY KEY, category TEXT, title TEXT,
                    photo TEXT, composition TEXT, description TEXT,
                    price INTEGER, created_at TEXT)"""
                )
                connection.execute(
                    """INSERT INTO assortment
                    VALUES (1, 'bouquets', 'Старый товар', NULL, 'Розы', '', 1000, '')"""
                )
                connection.execute(
                    """CREATE TABLE florist_requests (
                    id INTEGER PRIMARY KEY, user_id INTEGER, admin_id INTEGER,
                    status TEXT, created_at TEXT)"""
                )
                connection.execute(
                    """CREATE TABLE reviews (
                    id INTEGER PRIMARY KEY, client_name TEXT, text TEXT,
                    photo TEXT, created_at TEXT)"""
                )
                connection.commit()

            with (
                patch.object(db, "DATA_DIR", data_dir),
                patch.object(db, "DATABASE", database),
            ):
                db.init_db()

            with closing(sqlite3.connect(database)) as connection:
                product = connection.execute(
                    "SELECT title, status FROM assortment WHERE id = 1"
                ).fetchone()
                request_columns = {
                    row[1] for row in connection.execute(
                        "PRAGMA table_info(florist_requests)"
                    ).fetchall()
                }
                review_columns = {
                    row[1] for row in connection.execute(
                        "PRAGMA table_info(reviews)"
                    ).fetchall()
                }

        self.assertEqual(product, ("Старый товар", "draft"))
        self.assertTrue(
            {
                "request_type",
                "extras",
                "delivered_at",
                "client_message",
                "source_chat_id",
                "source_message_id",
                "delivery_details",
                "related_request_id",
            }.issubset(request_columns)
        )
        self.assertTrue({"user_id", "request_id", "rating", "is_published"}.issubset(review_columns))


class BotStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_bot_token_stops_before_database_initialization(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(bot_main, "load_dotenv"),
            patch.object(bot_main, "init_db") as init_db,
        ):
            with self.assertRaises(ValueError):
                await bot_main.main()

        init_db.assert_not_called()

    async def test_database_error_stops_bot_before_telegram_startup(self):
        initialization_error = db.DatabaseInitializationError("broken schema")

        with (
            patch.dict(os.environ, {"BOT_TOKEN": "123456:TEST_TOKEN"}),
            patch.object(bot_main, "load_dotenv"),
            patch.object(
                bot_main,
                "init_db",
                side_effect=initialization_error,
            ),
            patch.object(bot_main, "Bot") as bot_class,
            patch.object(bot_main, "Dispatcher") as dispatcher_class,
        ):
            with self.assertRaises(db.DatabaseInitializationError):
                await bot_main.main()

        # Ни Telegram-клиент, ни polling не создаются при неготовой схеме.
        bot_class.assert_not_called()
        dispatcher_class.assert_not_called()


if __name__ == "__main__":
    unittest.main()
