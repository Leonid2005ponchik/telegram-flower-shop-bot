import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.handlers import admin_assortment, admin_news, edit, register
from app.services import profile_service_db


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DatabaseResultContractTests(unittest.TestCase):
    """Не позволяет обработчикам игнорировать результат важных записей."""

    def test_confirmation_writes_are_not_used_as_bare_calls(self):
        checked_calls = {
            "save_profile",
            "update_profile_field",
            "save_news",
            "save_product",
            "update_product_field",
        }
        ignored_results = []

        for path in sorted((PROJECT_ROOT / "app" / "handlers").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Expr) or not isinstance(
                    node.value, ast.Call
                ):
                    continue

                function = node.value.func
                function_name = (
                    function.id if isinstance(function, ast.Name) else None
                )
                if function_name in checked_calls:
                    ignored_results.append(
                        f"{path.name}:{node.lineno}:{function_name}"
                    )

        self.assertEqual(
            ignored_results,
            [],
            "Результат записи в БД проигнорирован обработчиком",
        )

    def test_profile_update_requires_an_existing_database_row(self):
        connection = MagicMock()
        connection.cursor.return_value.rowcount = 0

        with patch.object(
            profile_service_db,
            "get_connection",
            return_value=connection,
        ):
            result = profile_service_db.update_profile_field(
                user_id=404,
                field="name",
                value="Новое имя",
            )

        self.assertFalse(result)
        connection.commit.assert_called_once_with()
        connection.close.assert_called_once_with()


class FailedWriteMessageTests(unittest.IsolatedAsyncioTestCase):
    def message(self, text="Значение"):
        return SimpleNamespace(
            text=text,
            from_user=SimpleNamespace(id=100),
            photo=[SimpleNamespace(file_id="photo-id")],
            answer=AsyncMock(),
        )

    def assert_only_error_was_reported(self, message):
        answers = [call.args[0].lower() for call in message.answer.await_args_list]
        self.assertTrue(any("❌" in answer for answer in answers))
        self.assertFalse(any("✅" in answer for answer in answers))
        self.assertFalse(any("успеш" in answer for answer in answers))

    async def test_registration_does_not_report_success_after_failed_save(self):
        message = self.message("Комментарий")
        state = AsyncMock()
        state.get_data.return_value = {"name": "Иван", "comment": "Комментарий"}

        with patch.object(register, "save_profile", return_value=False):
            await register.get_comment(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()

    async def test_profile_edit_does_not_report_success_after_failed_update(self):
        message = self.message("Иван")
        state = AsyncMock()

        with (
            patch.object(edit, "validate_name", return_value=(True, "Иван")),
            patch.object(edit, "update_profile_field", return_value=False),
        ):
            await edit.update_name(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()

    async def test_news_without_photo_does_not_report_failed_save_as_success(self):
        message = self.message()
        state = AsyncMock()
        state.get_data.return_value = {"title": "Новость", "text": "Текст"}

        with patch.object(admin_news, "save_news", return_value=False):
            await admin_news.skip_news_photo(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()

    async def test_news_with_photo_does_not_report_failed_save_as_success(self):
        message = self.message()
        state = AsyncMock()
        state.get_data.return_value = {
            "title": "Новость",
            "text": "Текст",
            "photo": "photo-id",
        }

        with patch.object(admin_news, "save_news", return_value=False):
            await admin_news.get_news_photo(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()

    async def test_product_creation_keeps_form_after_failed_save(self):
        message = self.message()
        state = AsyncMock()
        state.get_data.return_value = {
            "category": "Букеты",
            "title": "Ромашки",
            "photo": None,
            "composition": "Ромашки",
            "description": "Букет",
            "price": 1000,
        }

        with patch.object(admin_assortment, "save_product", return_value=False):
            await admin_assortment.save_product_handler(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()

    async def test_product_edit_does_not_report_failed_update_as_success(self):
        message = self.message("Новое название")
        state = AsyncMock()
        state.get_data.return_value = {"edit_product_id": 1}

        with patch.object(
            admin_assortment,
            "update_product_field",
            return_value=False,
        ):
            await admin_assortment.edit_title(message, state)

        self.assert_only_error_was_reported(message)
        state.clear.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
