import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.database import db
from app.services import admin_service, assortment_service, florist_service
from data.admins import get_admin_ids, is_admin


class AdminRegistryAndHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.database = self.data_dir / "registry.db"
        self.patches = (
            patch.object(db, "DATA_DIR", self.data_dir),
            patch.object(db, "DATABASE", self.database),
            patch.object(assortment_service, "DATABASE", self.database),
            patch.object(florist_service, "DATABASE", self.database),
        )
        for current in self.patches:
            current.start()
        db.init_db()

    def tearDown(self):
        for current in reversed(self.patches):
            current.stop()
        self.temp_dir.cleanup()

    def _product(self, title: str) -> int:
        assortment_service.save_product("bouquets", title, None, "Розы", "", 3500)
        product_id = assortment_service.get_products("bouquets")[0]["id"]
        assortment_service.publish_product(product_id)
        return product_id

    def test_database_admin_is_available_without_changing_env(self):
        new_admin_id = 987654321
        self.assertFalse(is_admin(new_admin_id))
        self.assertTrue(admin_service.add_database_admin(new_admin_id, added_by=1))
        self.assertFalse(admin_service.add_database_admin(new_admin_id, added_by=1))
        self.assertTrue(is_admin(new_admin_id))
        self.assertIn(new_admin_id, get_admin_ids())

    def test_history_contains_only_current_users_completed_purchases(self):
        first_product = self._product("Букет Анны")
        first_request = florist_service.create_order_request(
            101, first_product, {"delivery": True}
        )
        florist_service.assign_request(first_request["id"], 501)
        florist_service.confirm_order_by_user(101)

        other_product = self._product("Чужой букет")
        other_request = florist_service.create_order_request(202, other_product, {})
        florist_service.assign_request(other_request["id"], 501)
        florist_service.confirm_order_by_user(202)

        cancelled_product = self._product("Отменённый букет")
        florist_service.create_order_request(101, cancelled_product, {})
        florist_service.cancel_order_by_user(101)

        history = florist_service.get_order_history(101)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["request_id"], first_request["id"])
        self.assertEqual(history[0]["title"], "Букет Анны")
        self.assertNotIn(other_request["id"], [item["request_id"] for item in history])


if __name__ == "__main__":
    unittest.main()
