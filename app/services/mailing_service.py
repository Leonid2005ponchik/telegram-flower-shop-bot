import asyncio
import logging
from collections import Counter
from dataclasses import dataclass, field

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)

from app.services.news_formatter import format_news_message
from app.services.user_service import get_all_users


logger = logging.getLogger(__name__)

# Ограниченный параллелизм ускоряет большую рассылку, но не создаёт отдельный
# неограниченный запрос к Telegram для каждого пользователя одновременно.
MAILING_CONCURRENCY = 10
MAILING_RETRIES = 2


@dataclass
class MailingResult:
    """Итог рассылки с агрегированными причинами ошибок."""

    total: int = 0
    success: int = 0
    failures: Counter[str] = field(default_factory=Counter)
    aborted_reason: str | None = None

    @property
    def failed(self) -> int:
        return sum(self.failures.values())


async def _send_news_to_user(
    bot: Bot,
    user_id: int,
    news: dict,
    message_text: str,
    semaphore: asyncio.Semaphore,
) -> str | None:
    """Отправляет новость одному пользователю и возвращает причину сбоя."""
    for attempt in range(MAILING_RETRIES + 1):
        try:
            async with semaphore:
                if news.get("photo"):
                    await bot.send_photo(
                        user_id,
                        photo=news["photo"],
                        caption=message_text,
                    )
                else:
                    await bot.send_message(user_id, message_text)
            return None

        except TelegramRetryAfter as error:
            if attempt == MAILING_RETRIES:
                logger.warning(
                    "Лимит Telegram не снят после повторов для user_id=%s",
                    user_id,
                )
                return "Лимит запросов Telegram"

            # Ожидание выполняется вне semaphore: другие разрешённые отправки
            # не блокируются, пока конкретный запрос ждёт повторной попытки.
            logger.warning(
                "Telegram просит подождать %s с для user_id=%s",
                error.retry_after,
                user_id,
            )
            await asyncio.sleep(error.retry_after)

        except TelegramNetworkError:
            if attempt == MAILING_RETRIES:
                logger.exception(
                    "Сетевая ошибка после повторов для user_id=%s",
                    user_id,
                )
                return "Ошибка сети"

            delay = 2 ** attempt
            logger.warning(
                "Сетевая ошибка для user_id=%s, повтор через %s с",
                user_id,
                delay,
            )
            await asyncio.sleep(delay)

        except TelegramForbiddenError:
            logger.info("Пользователь %s заблокировал бота", user_id)
            return "Бот заблокирован пользователем"

        except TelegramBadRequest:
            logger.exception("Telegram отклонил сообщение для user_id=%s", user_id)
            return "Telegram отклонил сообщение"

        except TelegramAPIError:
            logger.exception("Ошибка Telegram API для user_id=%s", user_id)
            return "Другая ошибка Telegram API"

        except Exception:
            # Неожиданные ошибки не скрываются: traceback остаётся в журнале,
            # а администратор увидит их количество в итоговой статистике.
            logger.exception("Непредвиденная ошибка рассылки для user_id=%s", user_id)
            return "Внутренняя ошибка приложения"

    return "Внутренняя ошибка приложения"


async def send_news(bot: Bot, news: dict) -> MailingResult:
    """Параллельно рассылает новость и возвращает подробный итог операции."""
    users = get_all_users()
    if users is None:
        return MailingResult(
            aborted_reason="Не удалось получить список пользователей из БД."
        )

    result = MailingResult(total=len(users))
    if not users:
        return result

    # Форматирование выполняется один раз, а не заново для каждого адресата.
    message_text = format_news_message(news)
    semaphore = asyncio.Semaphore(MAILING_CONCURRENCY)
    outcomes = await asyncio.gather(
        *(
            _send_news_to_user(
                bot,
                user_id,
                news,
                message_text,
                semaphore,
            )
            for user_id in users
        )
    )

    result.success = sum(reason is None for reason in outcomes)
    result.failures.update(reason for reason in outcomes if reason is not None)
    return result
