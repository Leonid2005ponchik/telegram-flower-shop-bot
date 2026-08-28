import importlib
import unittest
from pathlib import Path

from aiogram import Router
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ModuleImportTests(unittest.TestCase):
    """Импортирует каждый модуль проекта, чтобы ловить циклы и пропавшие зависимости."""

    def test_every_python_module_imports_without_side_effect_errors(self):
        module_names = ["main", "run_dev"]
        for package in ("app", "data"):
            for path in (PROJECT_ROOT / package).rglob("*.py"):
                relative = path.relative_to(PROJECT_ROOT).with_suffix("")
                module_names.append(".".join(relative.parts))

        for module_name in sorted(set(module_names)):
            with self.subTest(module=module_name):
                importlib.import_module(module_name)

    def test_every_handler_module_has_a_non_empty_router(self):
        handlers_dir = PROJECT_ROOT / "app" / "handlers"
        for path in handlers_dir.glob("*.py"):
            if path.name == "__init__.py":
                continue
            module = importlib.import_module(f"app.handlers.{path.stem}")
            with self.subTest(module=module.__name__):
                self.assertIsInstance(module.router, Router)
                count = len(module.router.message.handlers)
                count += len(module.router.callback_query.handlers)
                self.assertGreater(count, 0)


class KeyboardAndAssetTests(unittest.TestCase):
    def test_static_keyboards_have_valid_non_empty_buttons(self):
        keyboard_dir = PROJECT_ROOT / "app" / "keyboards"
        for path in keyboard_dir.glob("*.py"):
            if path.name == "__init__.py":
                continue
            module = importlib.import_module(f"app.keyboards.{path.stem}")
            for name, value in vars(module).items():
                if isinstance(value, ReplyKeyboardMarkup):
                    buttons = [button for row in value.keyboard for button in row]
                elif isinstance(value, InlineKeyboardMarkup):
                    buttons = [button for row in value.inline_keyboard for button in row]
                else:
                    continue
                with self.subTest(module=module.__name__, keyboard=name):
                    self.assertTrue(buttons)
                    for button in buttons:
                        self.assertTrue(button.text.strip())
                        callback = getattr(button, "callback_data", None)
                        if callback:
                            self.assertLessEqual(len(callback.encode("utf-8")), 64)

if __name__ == "__main__":
    unittest.main()
