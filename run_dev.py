import subprocess
import sys
import time
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


# Все пути авторелоадера привязаны к местоположению run_dev.py. Поэтому команду
# можно запускать из любой директории: python C:\path\to\bot_flower\run_dev.py.
PROJECT_DIR = Path(__file__).resolve().parent
MAIN_FILE = PROJECT_DIR / "main.py"
DATA_DIR = PROJECT_DIR / "data"


class RestartHandler(FileSystemEventHandler):
    def __init__(self):
        super().__init__()
        self.process = None
        self.last_restart_time = 0  # Для предотвращения дребезга (debounce)
        self.debounce_interval = 1.0  # Минимальное время между перезапусками в секундах

    def restart(self):
        current_time = time.time()
        # Защита от слишком частых вызовов (дребезга) операционной системы
        if current_time - self.last_restart_time < self.debounce_interval:
            return
        
        self.last_restart_time = current_time

        # Безопасно завершаем старый процесс
        if self.process:
            print("🛑 Останавливаем старый процесс бота...")
            try:
                self.process.terminate()  # Сначала просим бота закрыться вежливо
                self.process.wait(timeout=3)  # Ждем до 3 секунд закрытия
            except subprocess.TimeoutExpired:
                print("⚠️ Бот не ответил на запрос остановки. Принудительно убиваем...")
                self.process.kill()  # Если завис — убиваем принудительно
                self.process.wait()

        print("🚀 Запуск новой версии бота (main.py)...")
        # Передаём абсолютный путь и проектный cwd: импорты, .env и остальные
        # ресурсы будут найдены одинаково при любом месте запуска run_dev.py.
        self.process = subprocess.Popen(
            [sys.executable, str(MAIN_FILE)],
            cwd=PROJECT_DIR
        )

    def on_modified(self, event):
        event_path = Path(event.src_path).resolve()

        # Игнорируем именно проектную data/ и каталоги __pycache__, не полагаясь
        # на случайное совпадение слова "data" в полном пути.
        if "__pycache__" in event_path.parts or DATA_DIR in event_path.parents:
            return

        if event_path.suffix == ".py" or event_path.name == ".env":
            print(f"🔄 Изменения обнаружены в файле: {event_path.name}. Перезапуск...")
            self.restart()


if __name__ == "__main__":
    print("📁 Мониторинг файлов запущен. Для остановки нажмите Ctrl+C")
    handler = RestartHandler()
    observer = Observer()

    # Наблюдаем за корнем проекта, а не за текущей директорией терминала.
    observer.schedule(handler, str(PROJECT_DIR), recursive=True)
    
    # Первичный запуск бота при старте скрипта
    handler.restart()
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n👋 Получен сигнал остановки авторелоадера...")
        observer.stop()
        if handler.process:
            print("🛑 Завершаем активный процесс бота...")
            handler.process.terminate()
            try:
                handler.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                handler.process.kill()
    
    observer.join()
    print("🏁 Мониторинг успешно завершен.")
