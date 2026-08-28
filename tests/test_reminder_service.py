import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.database import db
from app.services import profile_service_db, reminder_service


class ReminderDateTests(unittest.TestCase):
    def test_birthday_is_due_once_on_the_correct_day(self):
        profile = {
            "user_id": 1,
            "name": "Анна",
            "birthday": "04.08.1990",
            "important_dates": None,
        }

        due = reminder_service.collect_due_reminders(
            profile,
            date(2026, 8, 4),
        )
        not_due = reminder_service.collect_due_reminders(
            profile,
            date(2026, 8, 5),
        )

        self.assertEqual(len(due), 1)
        self.assertTrue(due[0].key.startswith("birthday:"))
        self.assertIn("днём рождения", due[0].text)
        self.assertEqual(not_due, [])

    def test_february_29_birthday_is_reminded_on_february_28(self):
        profile = {
            "user_id": 1,
            "name": "Анна",
            "birthday": "29.02.2000",
            "important_dates": None,
        }

        due = reminder_service.collect_due_reminders(
            profile,
            date(2025, 2, 28),
        )

        self.assertEqual(len(due), 1)

    def test_important_dates_are_due_seven_days_before_and_on_the_day(self):
        profile = {
            "user_id": 1,
            "name": "Анна",
            "birthday": None,
            "important_dates": (
                "День рождения мамы — 11.08\n"
                "Годовщина — 04.08"
            ),
        }

        due = reminder_service.collect_due_reminders(
            profile,
            date(2026, 8, 4),
        )

        self.assertEqual(len(due), 2)
        self.assertTrue(any("Через 7 дней" in item.text for item in due))
        self.assertTrue(any("Сегодня" in item.text for item in due))

    def test_important_date_parser_skips_invalid_and_duplicate_values(self):
        parsed = reminder_service.parse_important_dates(
            "Годовщина — 20.06\n"
            "Годовщина — 20.06\n"
            "Ошибка — 31.02\n"
            "Без даты"
        )

        self.assertEqual(
            parsed,
            [reminder_service.ImportantDate("Годовщина", 20, 6)],
        )


class ReminderDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_check_does_not_send_duplicate_birthday(self):
        profile = {
            "name": "Анна",
            "birthday": "04.08.1990",
            "important_dates": None,
        }
        bot = SimpleNamespace(send_message=AsyncMock())

        with (
            patch.object(reminder_service, "get_profile", return_value=profile),
            patch.object(
                reminder_service,
                "get_or_create_birthday_promo",
                return_value="Ромашки-2026-ABC123",
            ),
            patch.object(
                reminder_service,
                "claim_reminder",
                side_effect=[True, False],
            ),
        ):
            first = await reminder_service.send_due_reminders_for_user(
                bot, 100, date(2026, 8, 4)
            )
            second = await reminder_service.send_due_reminders_for_user(
                bot, 100, date(2026, 8, 4)
            )

        self.assertEqual(first.sent, 1)
        self.assertEqual(second.skipped, 1)
        bot.send_message.assert_awaited_once()
        self.assertIn(
            "Ромашки-2026-ABC123",
            bot.send_message.await_args.args[1],
        )

    async def test_temporary_send_error_releases_reminder_for_retry(self):
        profile = {
            "name": "Анна",
            "birthday": "04.08.1990",
            "important_dates": None,
        }
        bot = SimpleNamespace(
            send_message=AsyncMock(side_effect=RuntimeError("network"))
        )

        with (
            patch.object(reminder_service, "get_profile", return_value=profile),
            patch.object(
                reminder_service,
                "get_or_create_birthday_promo",
                return_value="Ромашки-2026-ABC123",
            ),
            patch.object(reminder_service, "claim_reminder", return_value=True),
            patch.object(reminder_service, "release_reminder") as release,
        ):
            result = await reminder_service.send_due_reminders_for_user(
                bot, 100, date(2026, 8, 4)
            )

        self.assertEqual(result.failed, 1)
        release.assert_called_once()


class ReminderDatabaseTests(unittest.TestCase):
    def test_reminder_claim_is_atomic_and_persistent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            database = data_dir / "reminders.db"
            with (
                patch.object(db, "DATA_DIR", data_dir),
                patch.object(db, "DATABASE", database),
            ):
                db.init_db()
                first = profile_service_db.claim_reminder(1, "birthday:08-04:2026")
                second = profile_service_db.claim_reminder(1, "birthday:08-04:2026")

        self.assertTrue(first)
        self.assertFalse(second)


if __name__ == "__main__":
    unittest.main()
