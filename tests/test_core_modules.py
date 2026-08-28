import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.database import db
from app.services import (
    content_service,
    news_service,
    profile_service,
    profile_service_db,
    user_service,
)
from app.services.news_formatter import format_news_message
from app.services.product_preview import create_product_caption
from app.validator.profile import (
    validate_birth_date,
    validate_important_dates,
    validate_name,
    validate_phone,
)
from app.validator.content import (
    NEWS_TITLE_MAX,
    validate_length,
    validate_optional_length,
)


class CoreDatabaseServicesTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.database = self.data_dir / "core.db"
        self.patches = (
            patch.object(db, "DATA_DIR", self.data_dir),
            patch.object(db, "DATABASE", self.database),
            patch.object(news_service, "DATABASE", self.database),
            patch.object(user_service, "DATABASE", self.database),
        )
        for current in self.patches:
            current.start()
        db.init_db()

    def tearDown(self):
        for current in reversed(self.patches):
            current.stop()
        self.temp_dir.cleanup()

    def test_user_service_is_idempotent_and_lists_users(self):
        self.assertTrue(user_service.add_user(100))
        self.assertTrue(user_service.add_user(100))
        self.assertTrue(user_service.add_user(200))
        self.assertCountEqual(user_service.get_all_users(), [100, 200])

    def test_news_crud_and_field_allowlist(self):
        self.assertTrue(news_service.save_news("Поставка", "Новые розы", None))
        news = news_service.get_news()
        self.assertEqual(len(news), 1)
        news_id = news[0]["id"]
        self.assertEqual(news_service.get_news_by_id(news_id)["title"], "Поставка")
        self.assertFalse(news_service.update_news(news_id, "created_at", "hack"))
        self.assertTrue(news_service.update_news(news_id, "title", "Обновление"))
        self.assertEqual(news_service.get_news_by_id(news_id)["title"], "Обновление")
        self.assertTrue(news_service.delete_news(news_id))
        self.assertFalse(news_service.delete_news(news_id))

    def test_profile_crud(self):
        profile = {
            "name": "Анна",
            "birthday": "04.08.1990",
            "favorite_flowers": "Розы",
            "phone": "+79991234567",
            "important_dates": "Годовщина — 10.10",
            "comment": "Позвонить заранее",
        }
        self.assertTrue(profile_service_db.save_profile(100, profile))
        self.assertTrue(profile_service_db.profile_exists(100))
        self.assertEqual(profile_service_db.get_profile(100)["name"], "Анна")
        self.assertTrue(profile_service_db.update_profile_field(100, "name", "Мария"))
        self.assertFalse(profile_service_db.update_profile_field(100, "user_id", 1))
        self.assertEqual(profile_service_db.get_profile(100)["name"], "Мария")


class FormatterAndValidatorTests(unittest.TestCase):
    def test_profile_validators_cover_valid_and_invalid_values(self):
        self.assertEqual(validate_name("  Анна-Мария "), (True, "Анна-Мария"))
        self.assertFalse(validate_name("A")[0])
        self.assertEqual(validate_phone("+7 (999) 123-45-67"), (True, "+79991234567"))
        self.assertFalse(validate_phone("123")[0])
        self.assertTrue(validate_birth_date("29.02.2000")[0])
        self.assertFalse(validate_birth_date("31.02.2000")[0])
        self.assertFalse(validate_birth_date("01.01.2999")[0])
        self.assertTrue(validate_important_dates("Годовщина — 10.10")[0])
        self.assertFalse(validate_important_dates("когда-нибудь")[0])

    def test_content_lengths_protect_telegram_cards(self):
        self.assertTrue(validate_length("Заголовок", NEWS_TITLE_MAX, "Заголовок")[0])
        self.assertFalse(
            validate_length("x" * (NEWS_TITLE_MAX + 1), NEWS_TITLE_MAX, "Заголовок")[0]
        )
        self.assertTrue(validate_optional_length("", 10, "Описание")[0])

    def test_text_formatters_handle_optional_fields(self):
        profile_text = profile_service.format_profile_end({"name": "Анна"})
        self.assertIn("Анна", profile_text)
        self.assertIn("День рождения: -", profile_text)

        news_text = format_news_message(
            {
                "title": "Поставка",
                "text": "Новые цветы",
                "created_at": "2026-08-04T10:00:00",
            }
        )
        self.assertIn("04.08.2026", news_text)

        product_text = create_product_caption(
            {
                "title": "Розы",
                "composition": "15 роз",
                "description": "",
                "price": 4500,
                "status": "published",
            },
            show_status=True,
        )
        self.assertIn("опубликован", product_text)

    def test_tip_helpers(self):
        with patch.object(content_service, "random", return_value=0.29):
            self.assertTrue(content_service.should_show_tip(0.3))
        with patch.object(content_service, "random", return_value=0.3):
            self.assertFalse(content_service.should_show_tip(0.3))
        self.assertTrue(content_service.get_tip_of_day())


if __name__ == "__main__":
    unittest.main()
