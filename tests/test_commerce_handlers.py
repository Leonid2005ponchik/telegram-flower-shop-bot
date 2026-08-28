import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.handlers import client_assortment, florist_request
from app.state.assortment import ClientAssortmentStates
from app.state.florist import FloristStates


class PreorderHandlerTests(unittest.IsolatedAsyncioTestCase):
    def _callback(self, data: str):
        return SimpleNamespace(
            data=data,
            from_user=SimpleNamespace(id=101),
            message=SimpleNamespace(
                answer=AsyncMock(),
                answer_photo=AsyncMock(),
                edit_reply_markup=AsyncMock(),
            ),
            answer=AsyncMock(),
            bot=SimpleNamespace(),
        )

    async def test_last_addon_step_only_shows_preorder_without_reserving(self):
        callback = self._callback("addon_delivery:yes")
        state = AsyncMock()
        state.get_data.return_value = {
            "order_product_id": 7,
            "extras": {"card": True},
        }
        product = {
            "id": 7,
            "title": "Розы",
            "composition": "15 роз",
            "description": "",
            "price": 4500,
            "photo": None,
            "status": "published",
        }
        with (
            patch.object(client_assortment, "get_product_by_id", return_value=product),
            patch.object(client_assortment, "create_order_request") as create_order,
        ):
            await client_assortment.select_addon_delivery(callback, state)

        create_order.assert_not_called()
        state.set_state.assert_awaited_with(
            ClientAssortmentStates.preorder_confirmation
        )
        markup = callback.message.answer.await_args.kwargs["reply_markup"]
        self.assertEqual(
            markup.inline_keyboard[0][0].callback_data,
            "make_preorder",
        )

    async def test_make_preorder_reserves_and_notifies_florists(self):
        callback = self._callback("make_preorder")
        state = AsyncMock()
        extras = {"delivery": True, "card": False}
        state.get_data.return_value = {
            "order_product_id": 7,
            "extras": extras,
        }
        request = {
            "id": 9,
            "user_id": 101,
            "status": "new",
            "admin_id": None,
            "product_id": 7,
        }
        with (
            patch.object(
                client_assortment,
                "create_order_request",
                return_value=request,
            ) as create_order,
            patch.object(
                client_assortment,
                "notify_florists_about_order",
                new=AsyncMock(return_value=1),
            ) as notify,
            patch.object(client_assortment, "is_business_hours", return_value=True),
        ):
            await client_assortment.make_preorder(callback, state)

        create_order.assert_called_once_with(101, 7, extras)
        notify.assert_awaited_once_with(callback.bot, request)
        state.clear.assert_awaited_once()


class DeliveryProblemHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_delivered_order_problem_opens_multimedia_support_form(self):
        callback = SimpleNamespace(
            data="order_problem:12",
            from_user=SimpleNamespace(id=101),
            message=SimpleNamespace(answer=AsyncMock()),
            answer=AsyncMock(),
        )
        state = AsyncMock()
        with (
            patch.object(
                client_assortment,
                "get_delivered_order_for_user",
                return_value={"id": 12},
            ),
            patch.object(client_assortment, "get_request_by_user", return_value=None),
        ):
            await client_assortment.start_order_problem(callback, state)

        state.set_data.assert_awaited_once_with({"support_order_id": 12})
        state.set_state.assert_awaited_once_with(
            FloristStates.waiting_support_message
        )
        self.assertIn(
            "фото",
            callback.message.answer.await_args.args[0],
        )


class FloristRequestMediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_photo_can_be_the_first_consultation_message(self):
        bot = SimpleNamespace()
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=101),
            chat=SimpleNamespace(id=101),
            message_id=33,
            text=None,
            caption=None,
            content_type="photo",
            bot=bot,
            answer=AsyncMock(),
        )
        state = AsyncMock()
        state.get_data.return_value = {}
        state.get_state.return_value = FloristStates.waiting_message.state
        request = {"id": 8, "user_id": 101, "request_type": "consultation"}
        with (
            patch.object(florist_request, "create_request", return_value=8) as create,
            patch.object(florist_request, "get_request_by_id", return_value=request),
            patch.object(
                florist_request,
                "notify_florists_about_request",
                new=AsyncMock(return_value=1),
            ),
            patch.object(florist_request, "is_business_hours", return_value=True),
        ):
            await florist_request.get_florist_message(message, state)

        create.assert_called_once_with(
            101,
            "Вложение Telegram: photo",
            101,
            33,
        )
        state.clear.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
