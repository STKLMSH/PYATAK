import logging
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import discord
from dotenv import load_dotenv

from .bot import Pyatak
from .service import GameService
from .storage import Storage
from .words import Dictionary


ROOT = Path(__file__).resolve().parent.parent

logger = logging.getLogger(__name__)


def main() -> None:
    # Загрузка переменных окружения
    load_dotenv(ROOT / ".env", interpolate=False)

    # Настройка логирования
    log_level = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()

    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        sys.exit("Некорректный LOG_LEVEL в .env")

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    logger.info("Запуск")

    # Загрузка словаря
    words = Dictionary.load()

    logger.info(
        "Словарь загружен. Допустимых: %s | загадываемых: %s",
        len(words.allowed),
        len(words.answers)
    )

    # Получение конфигурации
    token = os.getenv("DISCORD_TOKEN", "").strip()
    guild = os.getenv("GUILD_ID", "").strip()
    salt = os.getenv("WORD_SALT") or "pyatak"
    db_path = ROOT / (os.getenv("DB_PATH") or "state/games.sqlite3")

    # Проверка токена
    if not token or token == "YOUR_TOKEN":
        sys.exit("Укажите DISCORD_TOKEN в .env")

    # Проверка идентификатора сервера
    if guild and (not guild.isdecimal() or not int(guild)):
        sys.exit("Некорректный GUILD_ID")

    # Настройка часового пояса
    try:
        tz = ZoneInfo(os.getenv("TIMEZONE") or "Europe/Moscow")
    except (ZoneInfoNotFoundError, ValueError):
        sys.exit("Некорректный TIMEZONE в .env")

    # Инициализация базы данных
    storage = Storage(db_path)

    logger.info("База данных инициализирована: %s", db_path)

    # Создание игрового сервиса
    service = GameService(storage, words, tz, salt)

    # Создание Discord-клиента
    client = Pyatak(service, int(guild) if guild else None)

    # Запуск Discord-бота
    try:
        logger.info("Подключение к Discord")
        client.run(token, log_handler=None)

    except discord.PrivilegedIntentsRequired:
        sys.exit("Включите Message Content Intent на вкладке Bot в Discord Developer Portal.")

    except discord.LoginFailure:
        sys.exit("Discord отклонил токен")

    except discord.Forbidden:
        sys.exit("Проверьте GUILD_ID и права приложения")


if __name__ == "__main__":
    main()
