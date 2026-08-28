import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from app.keyboards.admin import active_chat_keyboard, take_client_keyboard
import app.services.florist_service as florist_service


class FloristDialogServiceTests(unittest.TestCase):
    """Регрессионные тесты жизненного цикла заявки к флористу."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "dialog_test.db"
        self.original_database = florist_service.DATABASE
        florist_service.DATABASE = str(self.database)

        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute(
                """
                CREATE TABLE florist_requests (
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
            connection.commit()

    def tearDown(self):
        florist_service.DATABASE = self.original_database
        self.temp_dir.cleanup()

    def test_request_exists_before_callback_is_created(self):
        request_id = florist_service.create_request(
            100,
            "Нужна консультация",
            source_chat_id=100,
            source_message_id=55,
        )

        self.assertIsInstance(request_id, int)
        request = florist_service.get_request_by_id(request_id)
        self.assertIsNotNone(request)
        self.assertEqual(request["client_message"], "Нужна консультация")
        self.assertEqual(request["source_chat_id"], 100)
        self.assertEqual(request["source_message_id"], 55)
        self.assertEqual(
            take_client_keyboard(request_id)
            .inline_keyboard[0][0]
            .callback_data,
            f"take_request:{request_id}"
        )
        self.assertIsNone(florist_service.create_request(100))

    def test_concurrent_assignment_has_only_one_winner(self):
        request_id = florist_service.create_request(100)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(
                    lambda admin_id: florist_service.assign_request(
                        request_id,
                        admin_id
                    ),
                    (501, 502)
                )
            )

        winners = [result for result in results if result is not None]
        self.assertEqual(len(winners), 1)

    def test_client_cannot_assign_own_request_to_themselves(self):
        request_id = florist_service.create_request(100)

        self.assertIsNone(florist_service.assign_request(request_id, 100))
        request = florist_service.get_request_by_id(request_id)
        self.assertEqual(request["status"], "new")
        self.assertIsNone(request["admin_id"])

    def test_assignment_changes_only_selected_request(self):
        request_id = florist_service.create_request(100)

        # Имитируем дубли, которые могли сохраниться до исправления.
        with closing(sqlite3.connect(self.database)) as connection:
            other_request_id = connection.execute(
                """
                INSERT INTO florist_requests (user_id, status)
                VALUES (100, 'new')
                """
            ).lastrowid
            connection.commit()

        florist_service.assign_request(request_id, 501)

        self.assertEqual(
            florist_service.get_request_by_id(request_id)["status"],
            "in_progress"
        )
        self.assertEqual(
            florist_service.get_request_by_id(other_request_id)["status"],
            "new"
        )

    def test_only_assigned_admin_can_close_dialog(self):
        request_id = florist_service.create_request(100)
        request = florist_service.assign_request(request_id, 501)

        self.assertIsNotNone(request)
        self.assertIsNone(florist_service.close_request(request_id, 999))
        self.assertIsNotNone(florist_service.get_active_request(100))

        closed = florist_service.close_request(request_id, 501)
        self.assertEqual(closed["status"], "closed")
        self.assertIsNone(florist_service.get_active_request(100))
        self.assertIsInstance(florist_service.create_request(100), int)

    def test_client_can_cancel_pending_and_finish_active_consultation(self):
        pending_id = florist_service.create_request(100)
        cancelled = florist_service.close_dialog_by_user(100, cancelled=True)
        self.assertEqual(cancelled["id"], pending_id)
        self.assertEqual(cancelled["resolution"], "cancelled_by_client")

        active_id = florist_service.create_request(100)
        florist_service.assign_request(active_id, 501)
        closed = florist_service.close_dialog_by_user(100, cancelled=False)
        self.assertEqual(closed["id"], active_id)
        self.assertEqual(closed["resolution"], "closed_by_client")

    def test_delivered_order_can_open_separate_support_request(self):
        # Для связанной поддержки достаточно минимального доставленного заказа.
        with closing(sqlite3.connect(self.database)) as connection:
            order_id = connection.execute(
                """INSERT INTO florist_requests
                (user_id, status, request_type, product_id, resolution, delivered_at)
                VALUES (100, 'closed', 'order', 7, 'purchased', '2026-08-07')"""
            ).lastrowid
            connection.commit()

        support = florist_service.create_support_request(
            100,
            order_id,
            "Букет доставили не по адресу",
            source_chat_id=100,
            source_message_id=88,
        )

        self.assertEqual(support["request_type"], "support")
        self.assertEqual(support["related_request_id"], order_id)
        self.assertEqual(support["source_message_id"], 88)
        self.assertIsNone(
            florist_service.create_support_request(100, order_id, "Дубликат")
        )

    def test_active_chat_buttons_use_request_id(self):
        keyboard = active_chat_keyboard(77)
        callback_values = [
            button.callback_data
            for row in keyboard.inline_keyboard
            for button in row
        ]

        self.assertEqual(
            callback_values,
            ["reply_request:77", "close_request:77"]
        )


if __name__ == "__main__":
    unittest.main()
