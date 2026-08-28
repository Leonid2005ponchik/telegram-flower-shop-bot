import ast
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Chat,
    Location,
    Message,
    PhotoSize,
    Sticker,
    Update,
    User,
)

from app.handlers import register
from app.state.profile import ProfileStates


PROJECT_ROOT = Path(__file__).resolve().parents[1]
HANDLERS_DIR = PROJECT_ROOT / "app" / "handlers"


class FsmTextFilterConfigurationTests(unittest.TestCase):
    """Защищает строковые FSM-обработчики от message.text == None."""

    def test_every_message_text_reader_has_text_filter(self):
        unsafe_handlers = []

        for path in sorted(HANDLERS_DIR.glob("*.py")):
            source = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(source)

            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue

                reads_message_text = any(
                    isinstance(item, ast.Attribute)
                    and isinstance(item.value, ast.Name)
                    and item.value.id == "message"
                    and item.attr == "text"
                    for item in ast.walk(node)
                )
                if not reads_message_text:
                    continue

                message_decorators = [
                    decorator
                    for decorator in node.decorator_list
                    if ".message" in (
                        ast.get_source_segment(source, decorator) or ""
                    )
                ]
                if message_decorators and not any(
                    any(
                        (filter_source := (
                            ast.get_source_segment(source, argument) or ""
                        ).strip()) == "F.text"
                        or (
                            filter_source.startswith("F.text")
                            and "!=" not in filter_source
                        )
                        for argument in decorator.args
                    )
                    for decorator in message_decorators
                ):
                    unsafe_handlers.append(f"{path.name}:{node.lineno}")

        self.assertEqual(
            unsafe_handlers,
            [],
            "Обработчики читают message.text без фильтра F.text",
        )


class RegistrationNonTextMessageTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_text_messages_do_not_break_registration_state(self):
        storage = MemoryStorage()
        dispatcher = Dispatcher(storage=storage)
        dispatcher.include_router(register.router)
        bot = Bot("123456:TEST_TOKEN")
        user_id = 100500
        key = StorageKey(
            bot_id=bot.id,
            chat_id=user_id,
            user_id=user_id,
        )

        def update(update_id: int, **content) -> Update:
            return Update(
                update_id=update_id,
                message=Message(
                    message_id=update_id,
                    date=datetime.now(),
                    chat=Chat(id=user_id, type="private"),
                    from_user=User(
                        id=user_id,
                        is_bot=False,
                        first_name="Test",
                    ),
                    **content,
                ),
            )

        non_text_updates = (
            update(
                1,
                photo=[
                    PhotoSize(
                        file_id="photo-id",
                        file_unique_id="photo-unique-id",
                        width=100,
                        height=100,
                    )
                ],
            ),
            update(
                2,
                sticker=Sticker(
                    file_id="sticker-id",
                    file_unique_id="sticker-unique-id",
                    type="regular",
                    width=100,
                    height=100,
                    is_animated=False,
                    is_video=False,
                ),
            ),
            update(3, location=Location(latitude=55.75, longitude=37.62)),
        )

        await storage.set_state(key, ProfileStates.name.state)
        await storage.set_data(key, {"unchanged": True})

        answer = AsyncMock()
        try:
            with (
                patch.object(Message, "answer", new=answer),
                patch.object(register, "validate_name") as validate_name,
                patch.object(register, "save_profile") as save_profile,
            ):
                for incoming_update in non_text_updates:
                    await dispatcher.feed_update(bot, incoming_update)

                # Нетекстовый контент обрабатывает только безопасная подсказка:
                # валидатор и сохранение формы не запускаются.
                validate_name.assert_not_called()
                save_profile.assert_not_called()

            self.assertEqual(
                await storage.get_state(key),
                ProfileStates.name.state,
            )
            self.assertEqual(
                await storage.get_data(key),
                {"unchanged": True},
            )
            self.assertEqual(answer.await_count, len(non_text_updates))
        finally:
            await bot.session.close()


if __name__ == "__main__":
    unittest.main()
