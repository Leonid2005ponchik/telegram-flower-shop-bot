import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.filters import StateFilter

from app.handlers import (
    admin_reply,
    cancle,
    client_chat,
    edit,
    florist_request,
    menu,
    menu_profile,
    navigation,
    register,
    start,
    view,
)


class BasicHandlerIsolationTests(unittest.TestCase):
    def test_menu_and_form_entry_handlers_require_empty_fsm_state(self):
        modules = (menu, menu_profile, view, edit, register, florist_request)
        for module in modules:
            for handler in module.router.message.handlers:
                filters = [item.callback for item in handler.filters]
                # FSM step handlers use a concrete State object; entry/menu
                # handlers must use StateFilter(None). Every handler in these
                # modules therefore needs some explicit state boundary.
                with self.subTest(module=module.__name__, handler=handler.callback.__name__):
                    self.assertTrue(
                        any(
                            isinstance(item, StateFilter)
                            or item.__class__.__name__ == "State"
                            for item in filters
                        )
                    )


class StartAndNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_clears_old_state_before_showing_menu(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100),
            bot=object(),
            answer=AsyncMock(),
        )
        state = AsyncMock()
        with (
            patch.object(start, "is_admin", return_value=False),
            patch.object(start, "add_user", return_value=True),
            patch.object(start, "send_due_reminders_for_user", new=AsyncMock()),
            patch.object(start, "should_show_tip", return_value=False),
        ):
            await start.cmd_start(message, state)
        state.clear.assert_awaited_once()
        message.answer.assert_awaited_once()

    async def test_main_menu_button_clears_current_state(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100),
            answer=AsyncMock(),
        )
        state = AsyncMock()
        with patch.object(navigation, "get_menu_for_user", return_value=object()):
            await navigation.back_to_menu(message, state)
        state.clear.assert_awaited_once()

    async def test_global_cancel_clears_state_and_temporary_data(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100),
            answer=AsyncMock(),
        )
        state = AsyncMock()
        with patch.object(cancle, "profile_exists", return_value=True):
            await cancle.cancel_process(message, state)
        state.clear.assert_awaited_once()


class ClientChatTests(unittest.IsolatedAsyncioTestCase):
    async def test_client_message_goes_only_to_assigned_florist(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100, full_name="Анна"),
            text="Когда доставка?",
            chat=SimpleNamespace(id=100),
            message_id=15,
            bot=bot,
            answer=AsyncMock(),
        )
        request = {"id": 7, "admin_id": 501, "status": "in_progress"}
        with patch.object(client_chat, "get_request_by_user", return_value=request):
            await client_chat.client_message(message)
        bot.send_message.assert_awaited_once()
        bot.copy_message.assert_awaited_once_with(
            chat_id=501,
            from_chat_id=100,
            message_id=15,
            reply_markup=bot.copy_message.await_args.kwargs["reply_markup"],
        )

    async def test_message_without_active_dialog_is_not_forwarded(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100, full_name="Анна"),
            text="Сообщение",
            bot=bot,
        )
        with patch.object(client_chat, "get_request_by_user", return_value=None):
            await client_chat.client_message(message)
        bot.send_message.assert_not_awaited()

    async def test_florist_can_send_photo_or_other_content_to_client(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=501),
            chat=SimpleNamespace(id=501),
            message_id=44,
            bot=bot,
            answer=AsyncMock(),
        )
        state = AsyncMock()
        state.get_data.return_value = {"request_id": 7}
        request = {
            "id": 7,
            "user_id": 100,
            "admin_id": 501,
            "status": "in_progress",
        }
        with patch.object(admin_reply, "get_request_by_id", return_value=request):
            await admin_reply.send_answer(message, state)

        bot.copy_message.assert_awaited_once_with(
            chat_id=100,
            from_chat_id=501,
            message_id=44,
        )
        message.answer.assert_awaited_once()

    async def test_self_assigned_dialog_is_never_forwarded_to_the_same_user(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100, full_name="Администратор"),
            text="Тест клиентского пути",
            bot=bot,
        )
        request = {"id": 7, "admin_id": 100, "status": "in_progress"}
        with patch.object(client_chat, "get_request_by_user", return_value=request):
            await client_chat.client_message(message)
        bot.send_message.assert_not_awaited()

    async def test_media_before_assignment_is_copied_to_all_florists(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=100, full_name="Анна"),
            chat=SimpleNamespace(id=100),
            message_id=20,
            bot=bot,
            answer=AsyncMock(),
        )
        request = {"id": 8, "admin_id": None, "status": "new"}
        with (
            patch.object(client_chat, "get_request_by_user", return_value=request),
            patch.object(
                client_chat,
                "get_florist_recipient_ids",
                return_value=(501, 502),
            ),
        ):
            await client_chat.client_message(message)

        self.assertEqual(bot.copy_message.await_count, 2)
        self.assertEqual(
            {call.kwargs["chat_id"] for call in bot.copy_message.await_args_list},
            {501, 502},
        )


if __name__ == "__main__":
    unittest.main()
