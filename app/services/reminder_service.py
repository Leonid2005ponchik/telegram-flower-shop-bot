import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError

from app.services.profile_service import birthday_message
from app.services.birthday_promo_service import get_or_create_birthday_promo
from app.services.profile_service_db import (
    claim_reminder,
    get_profile,
    get_profiles_for_reminders,
    release_reminder,
)


logger = logging.getLogger(__name__)
MOSCOW_TZ = ZoneInfo("Europe/Moscow")
REMINDER_HOUR = 9
IMPORTANT_REMINDER_DAYS = (7, 0)
DATE_PATTERN = re.compile(
    r"(?<!\d)(?P<day>\d{1,2})\.(?P<month>\d{1,2})"
    r"(?:\.(?P<year>\d{4}))?(?!\d)"
)


@dataclass(frozen=True)
class ImportantDate:
    label: str
    day: int
    month: int


@dataclass(frozen=True)
class DueReminder:
    key: str
    text: str


@dataclass
class ReminderRunResult:
    profiles: int = 0
    sent: int = 0
    skipped: int = 0
    failed: int = 0
    database_error: bool = False


def parse_important_dates(value: str | None) -> list[ImportantDate]:
    """Разбирает строки вида `Годовщина — 20.06`, разделённые переносом."""
    if not value:
        return []

    parsed = []
    seen = set()
    for part in re.split(r"[\n;]+", value):
        match = DATE_PATTERN.search(part)
        if not match:
            continue

        day = int(match.group("day"))
        month = int(match.group("month"))
        try:
            # 2000 — високосный год, поэтому 29.02 считается допустимой датой.
            date(2000, month, day)
        except ValueError:
            logger.warning("Некорректная важная дата пропущена: %r", part)
            continue

        label = (part[:match.start()] + part[match.end():]).strip(" —–-,:.")
        label = label or "Важная дата"
        identity = (label.casefold(), day, month)
        if identity in seen:
            continue
        seen.add(identity)
        parsed.append(ImportantDate(label=label, day=day, month=month))

    return parsed


def _annual_occurrence(today: date, month: int, day: int) -> date:
    """Возвращает ближайшее ежегодное событие, включая текущий день."""
    for year in (today.year, today.year + 1):
        try:
            occurrence = date(year, month, day)
        except ValueError:
            # Дату 29 февраля в невисокосный год напоминаем 28 февраля.
            occurrence = date(year, 2, 28)
        if occurrence >= today:
            return occurrence
    raise RuntimeError("Не удалось вычислить ежегодную дату")


def _important_key(event: ImportantDate, occurrence: date, days: int) -> str:
    label_hash = hashlib.sha1(
        event.label.casefold().encode("utf-8")
    ).hexdigest()[:12]
    return (
        f"important:{event.month:02d}-{event.day:02d}:"
        f"{label_hash}:{occurrence.year}:before-{days}"
    )


def collect_due_reminders(profile: dict, today: date) -> list[DueReminder]:
    """Формирует все напоминания профиля, актуальные на указанную дату."""
    reminders = []
    birthday = profile.get("birthday")
    if birthday:
        try:
            birthday_date = datetime.strptime(birthday, "%d.%m.%Y").date()
            occurrence = _annual_occurrence(
                today,
                birthday_date.month,
                birthday_date.day,
            )
            if occurrence == today:
                reminders.append(
                    DueReminder(
                        key=f"birthday:{birthday_date:%m-%d}:{occurrence.year}",
                        text=birthday_message(profile),
                    )
                )
        except ValueError:
            logger.warning(
                "Некорректный день рождения в профиле user_id=%s: %r",
                profile.get("user_id"),
                birthday,
            )

    for event in parse_important_dates(profile.get("important_dates")):
        occurrence = _annual_occurrence(today, event.month, event.day)
        days = (occurrence - today).days
        if days not in IMPORTANT_REMINDER_DAYS:
            continue

        if days == 0:
            text = (
                f"📅 Сегодня — {event.label}.\n\n"
                "Не забудьте поздравить близких или подготовиться к событию. "
                "Если нужен букет, наш флорист поможет с выбором. 💐"
            )
        else:
            text = (
                f"📅 Через {days} дней — {event.label} "
                f"({occurrence:%d.%m}).\n\n"
                "Можно заранее выбрать цветы или подарок, чтобы всё было готово "
                "к нужной дате. 💐"
            )

        reminders.append(
            DueReminder(
                key=_important_key(event, occurrence, days),
                text=text,
            )
        )

    return reminders


async def _send_profile_reminders(
    bot: Bot,
    profile: dict,
    today: date,
) -> ReminderRunResult:
    result = ReminderRunResult(profiles=1)
    user_id = profile["user_id"]

    for reminder in collect_due_reminders(profile, today):
        reminder_text = reminder.text
        if reminder.key.startswith("birthday:"):
            promo_code = get_or_create_birthday_promo(user_id, today.year)
            if not promo_code:
                # Поздравление по требованиям нельзя отправлять без промокода.
                # Резерв напоминания ещё не создан, поэтому следующий запуск
                # повторит попытку после восстановления БД.
                result.failed += 1
                continue
            reminder_text += (
                "\n\n🎁 Ваш персональный промокод:\n"
                f"{promo_code}\n\n"
                "Покажите его флористу при оформлении заказа."
            )

        # INSERT OR IGNORE делает защиту от дублей атомарной даже при
        # одновременной проверке из /start и фонового цикла.
        if not claim_reminder(user_id, reminder.key):
            result.skipped += 1
            continue

        try:
            await bot.send_message(user_id, reminder_text)
            result.sent += 1
        except TelegramForbiddenError:
            # Пользователь заблокировал бота. Не повторяем это уведомление
            # каждый раз до конца дня.
            logger.info("Напоминание недоступно для user_id=%s", user_id)
            result.failed += 1
        except Exception:
            # Для временной ошибки удаляем резерв: следующий запуск попробует
            # отправить то же напоминание повторно.
            release_reminder(user_id, reminder.key)
            logger.exception("Не удалось отправить напоминание user_id=%s", user_id)
            result.failed += 1

    return result


async def send_due_reminders_for_user(
    bot: Bot,
    user_id: int,
    today: date | None = None,
) -> ReminderRunResult:
    """Проверяет напоминания одного пользователя, например при /start."""
    profile = get_profile(user_id)
    if not profile:
        return ReminderRunResult()
    profile["user_id"] = user_id
    current_date = today or datetime.now(MOSCOW_TZ).date()
    return await _send_profile_reminders(bot, profile, current_date)


async def send_all_due_reminders(
    bot: Bot,
    today: date | None = None,
) -> ReminderRunResult:
    """Проверяет напоминания всех пользователей с заполненным профилем."""
    profiles = get_profiles_for_reminders()
    if profiles is None:
        return ReminderRunResult(database_error=True)

    current_date = today or datetime.now(MOSCOW_TZ).date()
    totals = ReminderRunResult(profiles=len(profiles))
    for profile in profiles:
        result = await _send_profile_reminders(bot, profile, current_date)
        totals.sent += result.sent
        totals.skipped += result.skipped
        totals.failed += result.failed
    return totals


async def reminder_loop(bot: Bot) -> None:
    """Проверяет даты при запуске и затем ежедневно в 09:00 по Москве."""
    while True:
        try:
            result = await send_all_due_reminders(bot)
            logger.info(
                "Проверка напоминаний: profiles=%s sent=%s skipped=%s failed=%s",
                result.profiles,
                result.sent,
                result.skipped,
                result.failed,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            # Ошибка фоновой задачи не должна завершать Telegram polling.
            logger.exception("Непредвиденная ошибка цикла напоминаний")

        now = datetime.now(MOSCOW_TZ)
        next_run = (now + timedelta(days=1)).replace(
            hour=REMINDER_HOUR,
            minute=0,
            second=0,
            microsecond=0,
        )
        await asyncio.sleep((next_run - now).total_seconds())
