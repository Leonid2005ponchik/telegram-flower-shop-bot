import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram import Bot, Dispatcher
from aiogram.filters import StateFilter
from aiogram.fsm.state import State
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Chat, Message, Update, User

from app.filters.admin import IsAdmin
from app.handlers import admin, admin_assortment, admin_news, admin_reply
from app.state.admin import NewsStates
from data.admins import ADMINS


ADMIN_MODULES = (
    admin,
    admin_news,
    admin_assortment,
    admin_reply,
)


class AdminRouterConfigurationTests(unittest.TestCase):
    """Не позволяет случайно добавить глобальный админский обработчик."""

    def test_every_admin_observer_has_common_admin_filter(self):
        for module in ADMIN_MODULES:
            for event_name in ("message", "callback_query"):
                observer = getattr(module.router, event_name)
                if not observer.handlers:
                    continue

                root_filters = [
                    item.callback
                    for item in observer._handler.filters
                ]
                self.assertTrue(
                    any(isinstance(item, IsAdmin) for item in root_filters),
                    f"{module.__name__}.{event_name} не защищён IsAdmin"
                )

    def test_every_admin_handler_has_explicit_state_filter(self):
        for module in ADMIN_MODULES:
            for event_name in ("message", "callback_query"):
                observer = getattr(module.router, event_name)
                for handler in observer.handlers:
                    filters = [item.callback for item in handler.filters]
                    self.assertTrue(
                        any(
                            isinstance(item, (State, StateFilter))
                            for item in filters
                        ),
                        f"{module.__name__}.{handler.callback.__name__} "
                        "не имеет FSM-фильтра"
                    )


class AdminFilterTests(unittest.IsolatedAsyncioTestCase):
    async def test_filter_allows_admin_and_rejects_client(self):
        admin_event = SimpleNamespace(
            from_user=SimpleNamespace(id=ADMINS[0])
        )
        client_event = SimpleNamespace(
            from_user=SimpleNamespace(id=-1)
        )

        self.assertTrue(await IsAdmin()(admin_event))
        self.assertFalse(await IsAdmin()(client_event))


class AdminRouterIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_dangerous_buttons_require_admin_and_correct_state(self):
        storage = MemoryStorage()
        dispatcher = Dispatcher(storage=storage)
        dispatcher.include_router(admin_news.router)
        dispatcher.include_router(admin_assortment.router)
        bot = Bot("123456:TEST_TOKEN")

        def update(update_id: int, user_id: int, text: str) -> Update:
            return Update(
                update_id=update_id,
                message=Message(
                    message_id=update_id,
                    date=datetime.now(),
                    chat=Chat(id=user_id, type="private"),
                    from_user=User(
                        id=user_id,
                        is_bot=False,
                        first_name="Test"
                    ),
                    text=text,
                )
            )

        admin_id = ADMINS[0]
        admin_key = StorageKey(
            bot_id=bot.id,
            chat_id=admin_id,
            user_id=admin_id
        )

        with (
            patch.object(Message, "answer", new=AsyncMock()),
            patch.object(admin_news, "save_news", return_value=True) as save_news,
            patch.object(admin_news, "update_news") as update_news,
            patch.object(
                admin_assortment,
                "save_product",
                return_value=True
            ) as save_product,
        ):
            # Клиент не проходит IsAdmin, даже если знает точный текст кнопки.
            await dispatcher.feed_update(
                bot,
                update(1, -1, "⏭ Пропустить фото")
            )

            # Администратор без NewsStates.photo также не запускает обработчик.
            await dispatcher.feed_update(
                bot,
                update(2, admin_id, "⏭ Пропустить фото")
            )

            # В правильном состоянии тот же обработчик работает.
            await storage.set_state(admin_key, NewsStates.photo.state)
            await storage.set_data(
                admin_key,
                {"title": "Заголовок", "text": "Текст"}
            )
            await dispatcher.feed_update(
                bot,
                update(3, admin_id, "⏭ Пропустить фото")
            )

            # Сохранение товара нельзя вызвать одним глобальным текстом.
            await dispatcher.feed_update(
                bot,
                update(4, -1, "✅ Сохранить товар")
            )

            # Отмена обязана завершать каждый этап редактирования. Особенно
            # важен edit_id: раньше общий обработчик принимал кнопку за ID.
            for update_id, edit_state in enumerate(
                (
                    NewsStates.edit_id,
                    NewsStates.edit_field,
                    NewsStates.edit_value,
                ),
                start=5,
            ):
                await storage.set_state(admin_key, edit_state.state)
                await storage.set_data(
                    admin_key,
                    {
                        "edit_news_id": 1,
                        "edit_field": "title",
                    }
                )
                await dispatcher.feed_update(
                    bot,
                    update(update_id, admin_id, "❌ Отмена")
                )

                self.assertIsNone(await storage.get_state(admin_key))
                self.assertEqual(await storage.get_data(admin_key), {})

            save_news.assert_called_once_with(
                title="Заголовок",
                text="Текст",
                photo=None
            )
            update_news.assert_not_called()
            save_product.assert_not_called()

        await bot.session.close()


if __name__ == "__main__":
    unittest.main()
