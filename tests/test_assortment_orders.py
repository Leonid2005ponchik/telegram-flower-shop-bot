import sqlite3
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from app.database import db
from app.services import assortment_service, florist_service, order_service
from app.services.order_service import is_business_hours
from app.keyboards.assortment import preorder_keyboard, product_order_keyboard


class AssortmentOrderLifecycleTests(unittest.TestCase):
    """Проверяет публикацию, конкурентный резерв, продажу и возврат товара."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "orders.db"
        self.patches = (
            patch.object(db, "DATA_DIR", Path(self.temp_dir.name)),
            patch.object(db, "DATABASE", self.database),
            patch.object(assortment_service, "DATABASE", self.database),
            patch.object(florist_service, "DATABASE", self.database),
        )
        for current_patch in self.patches:
            current_patch.start()
        db.init_db()
        self.assertTrue(
            assortment_service.save_product(
                "bouquets", "Розы", None, "15 роз", "Красный букет", 4500
            )
        )
        self.product_id = assortment_service.get_products("bouquets")[0]["id"]

    def tearDown(self):
        for current_patch in reversed(self.patches):
            current_patch.stop()
        self.temp_dir.cleanup()

    def test_draft_is_hidden_until_admin_publishes_it(self):
        self.assertEqual(assortment_service.get_published_products("bouquets"), [])
        self.assertTrue(assortment_service.publish_product(self.product_id))
        visible = assortment_service.get_published_products("bouquets")
        self.assertEqual([item["id"] for item in visible], [self.product_id])

    def test_offline_sale_hides_product_but_keeps_it_in_admin_category(self):
        assortment_service.publish_product(self.product_id)
        self.assertTrue(assortment_service.mark_product_sold_offline(self.product_id))
        self.assertEqual(assortment_service.get_published_products("bouquets"), [])

        admin_products = assortment_service.get_products("bouquets")
        self.assertEqual(len(admin_products), 1)
        self.assertEqual(admin_products[0]["id"], self.product_id)
        self.assertEqual(admin_products[0]["status"], "sold")

    def test_published_product_cannot_be_physically_deleted(self):
        assortment_service.publish_product(self.product_id)
        self.assertFalse(assortment_service.delete_product(self.product_id))
        self.assertIsNotNone(assortment_service.get_product_by_id(self.product_id))

    def test_unpublish_returns_product_to_drafts_and_hides_it_from_clients(self):
        assortment_service.publish_product(self.product_id)
        self.assertTrue(assortment_service.unpublish_product(self.product_id))

        self.assertEqual(assortment_service.get_published_products("bouquets"), [])
        product = assortment_service.get_product_by_id(self.product_id)
        self.assertEqual(product["status"], "draft")
        self.assertIsNone(product["published_at"])

        # После исправления администратор может опубликовать тот же товар снова.
        self.assertTrue(assortment_service.publish_product(self.product_id))

    def test_only_one_client_can_reserve_the_same_product(self):
        assortment_service.publish_product(self.product_id)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(
                executor.map(
                    lambda user_id: florist_service.create_order_request(
                        user_id, self.product_id
                    ),
                    (101, 202),
                )
            )
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(
            assortment_service.get_product_by_id(self.product_id)["status"],
            "reserved",
        )

    def test_order_reuses_pending_consultation_instead_of_failing(self):
        consultation_id = florist_service.create_request(101)
        assortment_service.publish_product(self.product_id)

        request = florist_service.create_order_request(
            101,
            self.product_id,
            {"card": True},
        )

        self.assertIsNotNone(request)
        self.assertEqual(request["id"], consultation_id)
        self.assertEqual(request["request_type"], "order")
        self.assertEqual(json.loads(request["extras"]), {"card": True})
        product = assortment_service.get_product_by_id(self.product_id)
        self.assertEqual(product["status"], "reserved")
        self.assertEqual(product["reserved_request_id"], consultation_id)

    def test_order_keeps_florist_from_active_consultation(self):
        consultation_id = florist_service.create_request(101)
        florist_service.assign_request(consultation_id, 501)
        assortment_service.publish_product(self.product_id)

        request = florist_service.create_order_request(101, self.product_id, {})

        self.assertIsNotNone(request)
        self.assertEqual(request["id"], consultation_id)
        self.assertEqual(request["status"], "in_progress")
        self.assertEqual(request["admin_id"], 501)
        self.assertEqual(request["request_type"], "order")

    def test_legacy_self_assignment_is_returned_to_florist_queue(self):
        consultation_id = florist_service.create_request(101)
        # Имитируем старую запись, созданную до запрета самоназначения.
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute(
                """UPDATE florist_requests
                SET admin_id = user_id, status = 'in_progress'
                WHERE id = ?""",
                (consultation_id,),
            )
            connection.commit()
        assortment_service.publish_product(self.product_id)

        request = florist_service.create_order_request(101, self.product_id, {})

        self.assertIsNotNone(request)
        self.assertEqual(request["id"], consultation_id)
        self.assertEqual(request["status"], "new")
        self.assertIsNone(request["admin_id"])
        self.assertEqual(request["request_type"], "order")

    def test_client_cancel_returns_product_to_catalog(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(101, self.product_id)
        cancelled = florist_service.cancel_order_by_user(101)
        self.assertEqual(cancelled["id"], request["id"])
        self.assertEqual(
            assortment_service.get_product_by_id(self.product_id)["status"],
            "published",
        )

    def test_purchase_hides_product_but_keeps_history(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(101, self.product_id)
        florist_service.assign_request(request["id"], 501)
        confirmed = florist_service.confirm_order_by_user(101)
        self.assertEqual(confirmed["resolution"], "purchased")
        product = assortment_service.get_product_by_id(self.product_id)
        self.assertIsNotNone(product)
        self.assertEqual(product["status"], "sold")
        self.assertEqual(assortment_service.get_published_products("bouquets"), [])
        active = florist_service.get_active_request(101)
        self.assertEqual(active["status"], "in_progress")
        self.assertEqual(active["resolution"], "purchased")

    def test_confirmed_purchase_chat_stays_open_until_delivery(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(101, self.product_id)
        florist_service.assign_request(request["id"], 501)
        florist_service.confirm_order_by_user(101)

        self.assertIsNone(florist_service.cancel_order_by_user(101))
        self.assertIsNone(florist_service.close_request(request["id"], 501))
        delivered = florist_service.mark_order_delivered(request["id"], 501)

        self.assertEqual(delivered["status"], "closed")
        self.assertIsNotNone(delivered["delivered_at"])
        self.assertIsNone(florist_service.get_active_request(101))

    def test_delivery_details_are_saved_before_purchase_confirmation(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(
            101,
            self.product_id,
            {"delivery": True},
        )
        florist_service.assign_request(request["id"], 501)

        self.assertTrue(
            florist_service.save_order_delivery_details(
                101,
                request["id"],
                "Москва, Цветочная улица, 5",
            )
        )
        confirmed = florist_service.confirm_order_by_user(101)

        self.assertEqual(
            confirmed["delivery_details"],
            "Москва, Цветочная улица, 5",
        )

    def test_purchase_cannot_be_confirmed_before_florist_joins(self):
        assortment_service.publish_product(self.product_id)
        florist_service.create_order_request(101, self.product_id)
        self.assertIsNone(florist_service.confirm_order_by_user(101))
        self.assertEqual(
            assortment_service.get_product_by_id(self.product_id)["status"],
            "reserved",
        )

    def test_new_order_stays_in_persistent_notification_queue(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(101, self.product_id)
        queued = florist_service.get_unnotified_order_requests()
        self.assertEqual([item["id"] for item in queued], [request["id"]])

    def test_florist_closing_unfinished_order_releases_product(self):
        assortment_service.publish_product(self.product_id)
        request = florist_service.create_order_request(101, self.product_id)
        florist_service.assign_request(request["id"], 501)
        florist_service.close_request(request["id"], 501)
        self.assertEqual(
            assortment_service.get_product_by_id(self.product_id)["status"],
            "published",
        )


class BusinessHoursTests(unittest.TestCase):
    def test_moscow_business_hours_boundaries(self):
        tz = ZoneInfo("Europe/Moscow")
        self.assertFalse(is_business_hours(datetime(2026, 8, 4, 8, 59, tzinfo=tz)))
        self.assertTrue(is_business_hours(datetime(2026, 8, 4, 9, 0, tzinfo=tz)))
        self.assertTrue(is_business_hours(datetime(2026, 8, 4, 20, 59, tzinfo=tz)))
        self.assertFalse(is_business_hours(datetime(2026, 8, 4, 21, 0, tzinfo=tz)))

    def test_product_card_has_order_and_back_buttons(self):
        keyboard = product_order_keyboard(17)
        callbacks = [
            button.callback_data
            for row in keyboard.inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks, ["order_product:17", "assortment_back"])

    def test_preorder_requires_separate_confirmation_button(self):
        callbacks = [
            button.callback_data
            for row in preorder_keyboard.inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks, ["make_preorder", "cancel_preorder"])


class OrderNotificationTests(unittest.IsolatedAsyncioTestCase):
    def _request(self, **changes):
        request = {
            "id": 9,
            "user_id": 101,
            "admin_id": None,
            "status": "new",
            "product_id": 7,
            "extras": "{}",
        }
        request.update(changes)
        return request

    async def test_new_order_is_not_sent_back_to_client_with_admin_rights(self):
        bot = SimpleNamespace(send_message=AsyncMock(), send_photo=AsyncMock())
        with (
            patch.object(
                order_service,
                "get_product_by_id",
                return_value={
                    "title": "Розы",
                    "photo": None,
                    "composition": "15 роз",
                    "description": "",
                    "price": 4500,
                },
            ),
            patch.object(order_service, "get_profile", return_value=None),
            patch.object(
                order_service,
                "get_florist_recipient_ids",
                return_value=(501,),
            ),
            patch.object(order_service, "mark_request_notified", return_value=True),
        ):
            notified = await order_service.notify_florists_about_order(
                bot,
                self._request(),
            )

        self.assertEqual(notified, 1)
        self.assertEqual(
            {call.args[0] for call in bot.send_message.await_args_list},
            {501},
        )

    async def test_converted_order_goes_only_to_assigned_florist(self):
        bot = SimpleNamespace(send_message=AsyncMock(), send_photo=AsyncMock())
        with (
            patch.object(
                order_service,
                "get_product_by_id",
                return_value={
                    "title": "Розы",
                    "photo": None,
                    "composition": "15 роз",
                    "description": "",
                    "price": 4500,
                },
            ),
            patch.object(order_service, "get_profile", return_value=None),
            patch.object(order_service, "mark_request_notified"),
        ):
            notified = await order_service.notify_florists_about_order(
                bot,
                self._request(status="in_progress", admin_id=501),
            )

        self.assertEqual(notified, 1)
        notification_call = bot.send_message.await_args_list[-1]
        self.assertEqual(notification_call.args[0], 501)
        keyboard = notification_call.kwargs["reply_markup"]
        self.assertEqual(
            keyboard.inline_keyboard[0][0].callback_data,
            "reply_request:9",
        )

    async def test_legacy_self_assignment_does_not_receive_admin_controls(self):
        bot = SimpleNamespace(send_message=AsyncMock(), send_photo=AsyncMock())
        with (
            patch.object(
                order_service,
                "get_product_by_id",
                return_value={
                    "title": "Розы",
                    "photo": None,
                    "composition": "15 роз",
                    "description": "",
                    "price": 4500,
                },
            ),
            patch.object(order_service, "get_profile", return_value=None),
        ):
            notified = await order_service.notify_florists_about_order(
                bot,
                self._request(status="in_progress", admin_id=101),
            )

        self.assertEqual(notified, 0)
        bot.send_message.assert_not_awaited()
        bot.send_photo.assert_not_awaited()

    async def test_consultation_text_is_sent_and_delivery_is_recorded(self):
        bot = SimpleNamespace(send_message=AsyncMock())
        request = self._request(
            request_type="consultation",
            product_id=None,
            client_message="Нужен букет к годовщине",
        )
        with (
            patch.object(order_service, "get_profile", return_value=None),
            patch.object(
                order_service,
                "get_florist_recipient_ids",
                return_value=(501,),
            ),
            patch.object(
                order_service,
                "mark_request_notified",
                return_value=True,
            ) as mark_notified,
        ):
            notified = await order_service.notify_florists_about_consultation(
                bot,
                request,
            )

        self.assertEqual(notified, 1)
        self.assertEqual(bot.send_message.await_args.args[0], 501)
        self.assertIn("Нужен букет к годовщине", bot.send_message.await_args.args[1])
        mark_notified.assert_called_once_with(9)

    async def test_consultation_media_is_copied_with_take_button(self):
        bot = SimpleNamespace(send_message=AsyncMock(), copy_message=AsyncMock())
        request = self._request(
            request_type="consultation",
            product_id=None,
            client_message="Вложение Telegram: photo",
            source_chat_id=101,
            source_message_id=77,
        )
        with (
            patch.object(order_service, "get_profile", return_value=None),
            patch.object(
                order_service,
                "get_florist_recipient_ids",
                return_value=(501,),
            ),
            patch.object(order_service, "mark_request_notified", return_value=True),
        ):
            notified = await order_service.notify_florists_about_consultation(
                bot,
                request,
            )

        self.assertEqual(notified, 1)
        copy_call = bot.copy_message.await_args
        self.assertEqual(copy_call.kwargs["chat_id"], 501)
        self.assertEqual(copy_call.kwargs["from_chat_id"], 101)
        self.assertEqual(copy_call.kwargs["message_id"], 77)
        self.assertEqual(
            copy_call.kwargs["reply_markup"].inline_keyboard[0][0].callback_data,
            "take_request:9",
        )

    async def test_pending_queue_is_retried_even_outside_business_hours(self):
        requests = [
            self._request(id=9, request_type="consultation"),
            self._request(id=10, request_type="order"),
        ]
        bot = object()
        with (
            patch.object(
                order_service,
                "get_unnotified_requests",
                return_value=requests,
            ),
            patch.object(
                order_service,
                "notify_florists_about_request",
                new=AsyncMock(return_value=1),
            ) as notify,
            patch.object(order_service, "is_business_hours", return_value=False),
        ):
            delivered = await order_service.notify_pending_requests(bot)

        self.assertEqual(delivered, 2)
        self.assertEqual(notify.await_count, 2)


if __name__ == "__main__":
    unittest.main()
