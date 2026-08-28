import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.database import db
from app.services import assortment_service, florist_service, profile_service_db
from app.services.birthday_promo_service import (
    get_birthday_clients,
    get_or_create_birthday_promo,
)
from app.services.order_service import format_order_extras
from app.services.review_service import (
    get_all_reviews,
    get_public_reviews,
    save_review,
    set_review_publication,
)


class CommerceDatabaseTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.database = self.data_dir / "commerce.db"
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

    def create_delivered_order(self, user_id: int, admin_id: int = 501) -> dict:
        assortment_service.save_product(
            "bouquets", f"Букет {user_id}", None, "Розы", "", 3000
        )
        product_id = assortment_service.get_products("bouquets")[0]["id"]
        assortment_service.publish_product(product_id)
        request = florist_service.create_order_request(
            user_id,
            product_id,
            {"card": True, "balloons": "gel", "packaging": False, "delivery": True},
        )
        florist_service.assign_request(request["id"], admin_id)
        florist_service.confirm_order_by_user(user_id)
        return florist_service.mark_order_delivered(request["id"], admin_id)


class BirthdayPromoTests(CommerceDatabaseTestCase):
    def test_promo_is_persistent_contains_brand_and_is_visible_to_admin(self):
        profile_service_db.save_profile(
            100,
            {
                "name": "Анна",
                "birthday": "04.08.1990",
                "favorite_flowers": "Розы",
                "phone": "+70000000000",
                "important_dates": None,
                "comment": None,
            },
        )
        first = get_or_create_birthday_promo(100, 2026)
        second = get_or_create_birthday_promo(100, 2026)
        birthdays = get_birthday_clients(date(2026, 8, 4))

        self.assertEqual(first, second)
        self.assertIn("Ромашки", first)
        self.assertEqual(birthdays[0]["promo_code"], first)
        self.assertEqual(birthdays[0]["name"], "Анна")


class AddonsAndReviewTests(CommerceDatabaseTestCase):
    def test_order_stores_and_formats_all_addon_answers(self):
        delivered = self.create_delivered_order(101)
        extras = json.loads(delivered["extras"])
        self.assertEqual(extras["balloons"], "gel")
        self.assertTrue(extras["card"])
        self.assertIn("открытка (1 шт.): да", format_order_extras(extras))
        self.assertIn("доставка: да", format_order_extras(delivered["extras"]))

    def test_only_assigned_florist_can_mark_delivery(self):
        assortment_service.save_product("bouquets", "Букет", None, "Розы", "", 3000)
        product_id = assortment_service.get_products("bouquets")[0]["id"]
        assortment_service.publish_product(product_id)
        request = florist_service.create_order_request(101, product_id, {})
        florist_service.assign_request(request["id"], 501)
        florist_service.confirm_order_by_user(101)

        self.assertIsNone(florist_service.mark_order_delivered(request["id"], 999))
        delivered = florist_service.mark_order_delivered(request["id"], 501)
        self.assertIsNotNone(delivered["delivered_at"])

    def test_reviews_are_unique_and_public_feed_is_anonymous_and_positive(self):
        first_order = self.create_delivered_order(101)
        second_order = self.create_delivered_order(202)

        self.assertTrue(save_review(101, first_order["id"], 5, "Прекрасный букет", "photo"))
        self.assertFalse(save_review(101, first_order["id"], 5, "Дубликат", None))
        self.assertTrue(save_review(202, second_order["id"], 2, "Доставка опоздала", None))

        all_reviews = get_all_reviews()
        self.assertEqual(len(all_reviews), 2)
        public_reviews = get_public_reviews()
        self.assertEqual(len(public_reviews), 1)
        self.assertEqual(public_reviews[0]["text"], "Прекрасный букет")
        positive_id = next(
            review["id"] for review in all_reviews if review["rating"] == 5
        )
        self.assertTrue(set_review_publication(positive_id, True))
        public_reviews = get_public_reviews()
        self.assertEqual(len(public_reviews), 1)
        self.assertEqual(public_reviews[0]["text"], "Прекрасный букет")
        self.assertNotIn("user_id", public_reviews[0])
        self.assertNotIn("request_id", public_reviews[0])

    def test_review_cannot_be_saved_before_delivery(self):
        self.assertFalse(save_review(404, 999, 5, "Несуществующий заказ", None))

    def test_positive_review_without_photo_is_public(self):
        order = self.create_delivered_order(303)
        self.assertTrue(save_review(303, order["id"], 5, "Красивые цветы", None))
        review = get_all_reviews()[0]
        self.assertTrue(review["is_published"])
        public = get_public_reviews()
        self.assertEqual(len(public), 1)
        self.assertEqual(public[0]["text"], "Красивые цветы")
        self.assertIsNone(public[0]["photo"])
        self.assertTrue(set_review_publication(review["id"], False))
        self.assertEqual(get_public_reviews(), [])
        self.assertTrue(set_review_publication(review["id"], True))
        self.assertEqual(len(get_public_reviews()), 1)


if __name__ == "__main__":
    unittest.main()
