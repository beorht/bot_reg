import secrets
import string
from typing import Optional


def generate_team_code(length: int = 6) -> str:
    """
    Генерирует криптографически безопасный случайный код команды из цифр.

    Args:
        length: Длина кода (по умолчанию 6)

    Returns:
        str: Код команды из цифр (например, "837429")
    """
    digits = string.digits
    return ''.join(secrets.choice(digits) for _ in range(length))


async def generate_unique_team_code(
    get_team_func,
    db_path: str,
    length: int = 6,
    max_attempts: int = 10
) -> str:
    """
    Генерирует уникальный код команды, проверяя его наличие в базе данных.

    Args:
        get_team_func: Async функция для проверки существования кода в БД
        db_path: Путь к базе данных
        length: Длина кода
        max_attempts: Максимальное количество попыток

    Returns:
        str: Уникальный код команды

    Raises:
        Exception: Если не удалось сгенерировать уникальный код за max_attempts попыток
    """
    for attempt in range(max_attempts):
        code = generate_team_code(length)
        existing_team = await get_team_func(db_path, code)
        if not existing_team:
            return code

    raise Exception(f"Не удалось сгенерировать уникальный код команды за {max_attempts} попыток")


def normalize_team_code(code: str) -> str:
    """
    Нормализует код команды (убирает пробелы и нецифровые символы).

    Args:
        code: Введённый пользователем код

    Returns:
        str: Нормализованный код (только цифры)
    """
    return ''.join(c for c in code.strip() if c.isdigit())
