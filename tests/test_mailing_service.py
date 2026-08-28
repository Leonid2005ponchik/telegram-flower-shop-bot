import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import SendMessage

from app.handlers import admin_news, register
from app.services import mailing_service
from data import admins
from data.admins import _parse_admin_ids


class MailingServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_sends_messages_concurrently_with_a_limit(self):
        active = 0
        maximum_active = 0

        async def send_message(*args, **kwargs):
            nonlocal active, maximum_active
            active += 1
            maximum_active = max(maximum_active, active)
            await asyncio.sleep(0.01)
            active -= 1

        bot = SimpleNamespace(send_message=AsyncMock(side_effect=send_message))
        users = list(range(25))
        with patch.object(mailing_service, "get_all_users", return_value=users):
            result = await mailing_service.send_news(
                bot,
                {"title": "Новость", "text": "Текст", "photo": None},
            )

        self.assertEqual(result.success, len(users))
        self.assertEqual(result.failed, 0)
        self.assertGreater(maximum_active, 1)
        self.assertLessEqual(maximum_active, mailing_service.MAILING_CONCURRENCY)

    async def test_reports_failure_reasons(self):
        async def send_message(user_id, text):
            if user_id == 2:
                raise TelegramForbiddenError(
                    method=SendMessage(chat_id=user_id, text=text),
                    message="bot was blocked",
                )

        bot = SimpleNamespace(send_message=AsyncMock(side_effect=send_message))
        with patch.object(mailing_service, "get_all_users", return_value=[1, 2]):
            result = await mailing_service.send_news(
                bot,
                {"title": "Новость", "text": "Текст", "photo": None},
            )

        self.assertEqual(result.success, 1)
        self.assertEqual(result.failed, 1)
        self.assertEqual(result.failures["Бот заблокирован пользователем"], 1)

    async def test_retries_after_telegram_rate_limit(self):
        calls = 0

        async def send_message(user_id, text):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise TelegramRetryAfter(
                    method=SendMessage(chat_id=user_id, text=text),
                    message="retry later",
                    retry_after=1,
                )

        bot = SimpleNamespace(send_message=AsyncMock(side_effect=send_message))
        with (
            patch.object(mailing_service, "get_all_users", return_value=[1]),
            patch.object(mailing_service.asyncio, "sleep", new=AsyncMock()),
        ):
            result = await mailing_service.send_news(
                bot,
                {"title": "Новость", "text": "Текст", "photo": None},
            )

        self.assertEqual(calls, 2)
        self.assertEqual(result.success, 1)

    async def test_database_read_error_aborts_mailing(self):
        bot = SimpleNamespace(send_message=AsyncMock())
        with patch.object(mailing_service, "get_all_users", return_value=None):
            result = await mailing_service.send_news(
                bot,
                {"title": "Новость", "text": "Текст", "photo": None},
            )

        self.assertIsNotNone(result.aborted_reason)
        bot.send_message.assert_not_awaited()


class AdminConfigurationTests(unittest.IsolatedAsyncioTestCase):
    def test_admin_ids_are_parsed_without_duplicates(self):
        self.assertEqual(_parse_admin_ids("10, 20, bad, 10"), (10, 20))

    def test_client_is_excluded_from_own_florist_notification(self):
        with patch.object(admins, "get_admin_ids", return_value=(100, 200, 300)):
            recipients = admins.get_florist_recipient_ids(200)

        self.assertEqual(recipients, (100, 300))

    async def test_registration_builds_menu_for_current_user(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=777),
            answer=AsyncMock(),
        )
        state = AsyncMock()
        menu = object()

        with (
            patch.object(register, "save_profile", return_value=True),
            patch.object(register, "get_menu_for_user", return_value=menu) as get_menu,
        ):
            saved = await register._save_completed_profile(
                message,
                state,
                {"name": "Администратор"},
            )

        self.assertTrue(saved)
        get_menu.assert_called_once_with(777)
        self.assertIs(message.answer.await_args.kwargs["reply_markup"], menu)


if __name__ == "__main__":
    unittest.main()
