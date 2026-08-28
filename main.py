import asyncio # для асинхронных запросов в телеграмм 
import logging # для логирования ошибок 
import os # для работы с системой
from contextlib import suppress
from pathlib import Path

from aiogram import Bot, Dispatcher # для создания телеграмм ботов 
from dotenv import load_dotenv # безопасное хранение конфид. данных 


from app.handlers import start, menu
from aiogram.fsm.storage.memory import MemoryStorage # для хранения временной памяти 
from app.database.db import DatabaseInitializationError, init_db
import app.handlers.view  as view_profile
import app.handlers.register as register_profile
import app.handlers.navigation as navigation_profile
import app.handlers.menu_profile as menu_profile
import app.handlers.edit as edit_profile
import app.handlers.cancle as cancle_profile
from app.handlers import admin
from app.handlers import admin_news
from app.handlers import admin_assortment
from app.handlers import florist_request
from app.handlers import admin_reply
from app.handlers import client_chat
from app.handlers import client_assortment
from app.handlers import client_reviews
from app.services.reminder_service import reminder_loop
from app.services.order_service import order_notification_loop


# Абсолютный путь гарантирует загрузку проектного .env при запуске main.py
# из планировщика, IDE, службы или любой другой рабочей директории.
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"




async def main() -> None:
    """
    Точка входа в приложение.
    """
    # Загружаем именно .env из корня проекта, независимо от текущего cwd.
    load_dotenv(dotenv_path=ENV_FILE)

    # Получаем токен и проверяем его наличие
    token = os.getenv("BOT_TOKEN")
    if not token:
        logging.critical("Переменная BOT_TOKEN не найдена в окружении системы!")
        raise ValueError("Переменная токена не найдена в окружении системы")

    # Бот не должен принимать сообщения, пока схема БД не готова. Исключение
    # намеренно не подавляется: процесс завершится с ненулевым кодом, и служба
    # запуска сможет определить сбой вместо работы поломанного экземпляра.
    try:
        init_db()
    except DatabaseInitializationError:
        logging.critical("Запуск бота остановлен: база данных не готова.")
        raise

    # Инициализируем объекты Бота и Диспетчера
    bot = Bot(token=token)
    dp = Dispatcher(storage=MemoryStorage())

    # Подключаем обработчики (роутеры)
    # Глобальную отмену подключаем первой: aiogram останавливает
    # поиск после первого подошедшего обработчика. Иначе FSM-шаг регистрации
    # может принять текст кнопки «Отменить» как обычный ответ.
    dp.include_router(cancle_profile.router)
    dp.include_router(start.router)
    dp.include_router(menu.router)
    dp.include_router(view_profile.router)
    dp.include_router(register_profile.router)
    dp.include_router(navigation_profile.router)
    dp.include_router(menu_profile.router)
    dp.include_router(edit_profile.router)
    dp.include_router(admin.router)
    dp.include_router(admin_news.router)
    dp.include_router(
        admin_assortment.router
    )
    # Каталог подключён до общего обработчика клиентских сообщений, чтобы
    # кнопки заказа и отмены не пересылались флористу как обычный текст.
    dp.include_router(
        client_assortment.router
    )
    dp.include_router(
        client_reviews.router
    )
    dp.include_router(
        florist_request.router
    )
    dp.include_router(
        admin_reply.router
    )
    dp.include_router(
        client_chat.router
    )


    logging.info("Бот успешно запущен и начинает опрос серверов Telegram...")

    # Запускаем Long Polling (опрос обновлений)
    # Очищаем очередь старых сообщений (drop_pending_updates=True), 
    # чтобы бот не спамил ответами на сообщения, присланные пока он был выключен
    await bot.delete_webhook(drop_pending_updates=True)

    # Фоновая задача проверяет напоминания сразу после запуска и затем ежедневно.
    # В finally она всегда отменяется вместе с polling, поэтому не остаётся
    # зависших задач при штатной остановке или исключении.
    reminder_task = asyncio.create_task(reminder_loop(bot))
    order_task = asyncio.create_task(order_notification_loop(bot))
    try:
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()
        order_task.cancel()
        with suppress(asyncio.CancelledError):
            await reminder_task
        with suppress(asyncio.CancelledError):
            await order_task


if __name__ == "__main__":
    # Настройка логирования: время | уровень | сообщение
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    # Асинхронный запуск
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот успешно остановлен.")
