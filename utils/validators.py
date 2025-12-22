import re
from typing import Tuple


def validate_full_name(full_name: str) -> Tuple[bool, str, str]:
    """
    Валидирует полное имя (имя и фамилия через пробел).

    Args:
        full_name: Полное имя для валидации (Имя Фамилия)

    Returns:
        Tuple[bool, str, str]: (is_valid, first_name, last_name) или (False, error_message, "")
    """
    if not full_name or not full_name.strip():
        return False, "Имя и фамилия не могут быть пустыми", ""

    full_name = full_name.strip()
    parts = full_name.split()

    if len(parts) < 2:
        return False, "Введите имя и фамилию через пробел (например: Иван Иванов)", ""

    if len(parts) > 2:
        return False, "Введите только имя и фамилию через пробел (например: Иван Иванов)", ""

    first_name, last_name = parts[0], parts[1]

    # Валидация имени
    is_valid, error_msg = validate_name(first_name)
    if not is_valid:
        return False, f"Ошибка в имени: {error_msg}", ""

    # Валидация фамилии
    is_valid, error_msg = validate_name(last_name)
    if not is_valid:
        return False, f"Ошибка в фамилии: {error_msg}", ""

    return True, first_name, last_name


def validate_name(name: str) -> Tuple[bool, str]:
    """
    Валидирует имя или фамилию пользователя.

    Args:
        name: Имя или фамилия для валидации

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not name or not name.strip():
        return False, "Имя не может быть пустым"

    name = name.strip()

    if len(name) < 2:
        return False, "Имя должно содержать минимум 2 символа"

    if len(name) > 50:
        return False, "Имя не должно превышать 50 символов"

    # Разрешаем буквы (любой алфавит), пробелы, дефисы и апострофы
    if not re.match(r"^[\w\s\-']+$", name, re.UNICODE):
        return False, "Имя может содержать только буквы, пробелы, дефисы и апострофы"

    return True, ""


def validate_team_name(team_name: str) -> Tuple[bool, str]:
    """
    Валидирует название команды.

    Args:
        team_name: Название команды для валидации

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not team_name or not team_name.strip():
        return False, "Название команды не может быть пустым"

    team_name = team_name.strip()

    if len(team_name) < 2:
        return False, "Название команды должно содержать минимум 2 символа"

    if len(team_name) > 100:
        return False, "Название команды не должно превышать 100 символов"

    return True, ""


def validate_team_code(code: str) -> Tuple[bool, str]:
    """
    Валидирует формат кода команды (только цифры).

    Args:
        code: Код команды для валидации

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not code or not code.strip():
        return False, "Код команды не может быть пустым"

    # Убираем пробелы и нецифровые символы
    code = ''.join(c for c in code.strip() if c.isdigit())

    if not code:
        return False, "Код команды должен содержать цифры"

    if len(code) < 4:
        return False, "Код команды должен содержать минимум 4 цифры"

    if len(code) > 10:
        return False, "Код команды должен содержать максимум 10 цифр"

    return True, ""


def validate_url(url: str) -> Tuple[bool, str]:
    """
    Валидирует URL адрес.

    Args:
        url: URL для валидации

    Returns:
        Tuple[bool, str]: (is_valid, error_message)
    """
    if not url or not url.strip():
        return False, "URL не может быть пустым"

    url = url.strip()

    if len(url) < 10:
        return False, "URL слишком короткий"

    if len(url) > 2048:
        return False, "URL слишком длинный (максимум 2048 символов)"

    # Проверка на наличие протокола http:// или https://
    url_pattern = re.compile(
        r'^https?://'  # http:// или https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # домен
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # или IP
        r'(?::\d+)?'  # опциональный порт
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)

    if not url_pattern.match(url):
        return False, "Некорректный формат URL. URL должен начинаться с http:// или https://"

    return True, ""
