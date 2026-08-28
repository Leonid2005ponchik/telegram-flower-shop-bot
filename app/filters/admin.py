from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from data.admins import is_admin


class IsAdmin(BaseFilter):
    """Пропускает событие только от Telegram-пользователя из списка админов."""

    async def __call__(self, event: TelegramObject) -> bool:
        # Message и CallbackQuery имеют from_user. getattr защищает фильтр от
        # других типов событий без автора и по умолчанию запрещает им доступ.
        user = getattr(event, "from_user", None)
        return bool(user and is_admin(user.id))
