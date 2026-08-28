"""Нейтральный контент, который безопасно хранить в публичном репозитории."""

from datetime import date
from random import random

from data.tips import FLOWER_TIPS


def should_show_tip(chance: float = 0.3) -> bool:
    """Определяет, нужно ли показать пользователю совет дня."""
    return random() < chance


def get_tip_of_day() -> str:
    """Возвращает один и тот же совет для всех пользователей в текущий день."""
    return FLOWER_TIPS[date.today().toordinal() % len(FLOWER_TIPS)]
