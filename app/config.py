import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE)


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = os.getenv("ADMIN_IDS", "")

# Контакты берутся только из локального .env. Безопасные значения по умолчанию
# не раскрывают данные магазина в публичном репозитории.
SHOP_NAME = os.getenv("SHOP_NAME", "Цветочный магазин")
SHOP_PHONE = os.getenv("SHOP_PHONE", "")
SHOP_ADDRESS = os.getenv("SHOP_ADDRESS", "")
SHOP_VK = os.getenv("SHOP_VK", "")
SHOP_TELEGRAM = os.getenv("SHOP_TELEGRAM", "")
SHOP_INSTAGRAM = os.getenv("SHOP_INSTAGRAM", "")
SHOP_WEBSITE = os.getenv("SHOP_WEBSITE", "")
SHOP_WORKING_HOURS = os.getenv("SHOP_WORKING_HOURS", "Ежедневно, 09:00–21:00")
SHOP_DELIVERY_DETAILS = os.getenv(
    "SHOP_DELIVERY_DETAILS",
    "Условия и стоимость доставки уточняйте у флориста.",
)
