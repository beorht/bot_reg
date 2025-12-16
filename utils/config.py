import os
from typing import List
from dotenv import load_dotenv


def load_config() -> dict:
    """
    Загрузить и валидировать конфигурацию из .env файла.

    Returns:
        dict: Словарь с конфигурацией (BOT_TOKEN, ADMIN_IDS, DATABASE_PATH, LOG_FILE_PATH)

    Raises:
        ValueError: Если BOT_TOKEN не найден или ADMIN_IDS имеет неверный формат
    """
    load_dotenv()

    bot_token = os.getenv('BOT_TOKEN')
    if not bot_token:
        raise ValueError("BOT_TOKEN не найден в .env файле")

    admin_ids_str = os.getenv('ADMIN_IDS', '')
    admin_ids: List[int] = []
    if admin_ids_str:
        try:
            admin_ids = [int(id.strip()) for id in admin_ids_str.split(',') if id.strip()]
        except ValueError:
            raise ValueError("ADMIN_IDS должен содержать ID через запятую (числа)")

    db_path = os.getenv('DATABASE_PATH', 'registration.db')
    log_file_path = os.getenv('LOG_FILE_PATH', 'logs/bot.log')

    return {
        'BOT_TOKEN': bot_token,
        'ADMIN_IDS': admin_ids,
        'DATABASE_PATH': db_path,
        'LOG_FILE_PATH': log_file_path
    }
