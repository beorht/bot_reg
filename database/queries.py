from typing import Optional, List, Dict, Any
from database.models import get_db_connection


async def create_team(db_path: str, name: str, code: str, leader_id: int) -> int:
    """
    Создаёт новую команду в базе данных.

    Args:
        db_path: Путь к БД
        name: Название команды
        code: Уникальный код команды
        leader_id: Telegram ID лидера команды

    Returns:
        int: ID созданной команды

    Raises:
        Exception: Если код команды уже существует (UNIQUE constraint)
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "INSERT INTO teams (name, code, leader_id) VALUES (?, ?, ?)",
            (name, code, leader_id)
        )
        return cursor.lastrowid


async def create_participant(
    db_path: str,
    telegram_id: int,
    first_name: str,
    last_name: str,
    team_id: Optional[int] = None,
    is_leader: int = 0
) -> int:
    """
    Создаёт нового участника в базе данных.

    Args:
        db_path: Путь к БД
        telegram_id: Telegram ID пользователя
        first_name: Имя
        last_name: Фамилия
        team_id: ID команды (опционально)
        is_leader: Флаг лидера (1 или 0)

    Returns:
        int: ID созданного участника

    Raises:
        Exception: Если telegram_id уже существует (UNIQUE constraint)
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "INSERT INTO participants (telegram_id, first_name, last_name, team_id, is_leader) "
            "VALUES (?, ?, ?, ?, ?)",
            (telegram_id, first_name, last_name, team_id, is_leader)
        )
        return cursor.lastrowid


async def get_team_by_code(db_path: str, code: str) -> Optional[Dict[str, Any]]:
    """
    Получает команду по её коду.

    Args:
        db_path: Путь к БД
        code: Код команды

    Returns:
        Optional[Dict]: Данные команды или None если не найдена
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, name, code, leader_id, created_at FROM teams WHERE code = ?",
            (code,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None


async def get_team_by_id(db_path: str, team_id: int) -> Optional[Dict[str, Any]]:
    """
    Получает команду по её ID.

    Args:
        db_path: Путь к БД
        team_id: ID команды

    Returns:
        Optional[Dict]: Данные команды или None если не найдена
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, name, code, leader_id, created_at FROM teams WHERE id = ?",
            (team_id,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None


async def get_team_by_name(db_path: str, name: str) -> Optional[Dict[str, Any]]:
    """
    Получает команду по её названию (без учета регистра).

    Args:
        db_path: Путь к БД
        name: Название команды

    Returns:
        Optional[Dict]: Данные команды или None если не найдена
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, name, code, leader_id, created_at FROM teams WHERE LOWER(name) = LOWER(?)",
            (name,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None


async def get_participant_by_telegram_id(
    db_path: str,
    telegram_id: int
) -> Optional[Dict[str, Any]]:
    """
    Получает участника по его Telegram ID.

    Args:
        db_path: Путь к БД
        telegram_id: Telegram ID пользователя

    Returns:
        Optional[Dict]: Данные участника или None если не найден
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, telegram_id, first_name, last_name, team_id, is_leader, created_at "
            "FROM participants WHERE telegram_id = ?",
            (telegram_id,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None


async def update_participant_team(
    db_path: str,
    telegram_id: int,
    team_id: int
) -> bool:
    """
    Обновляет команду участника.

    Args:
        db_path: Путь к БД
        telegram_id: Telegram ID участника
        team_id: ID команды

    Returns:
        bool: True если обновление успешно
    """
    async with get_db_connection(db_path) as db:
        await db.execute(
            "UPDATE participants SET team_id = ? WHERE telegram_id = ?",
            (team_id, telegram_id)
        )
        return True


async def get_all_registrations(db_path: str) -> List[Dict[str, Any]]:
    """
    Получает все регистрации, сгруппированные по командам.

    Returns:
        List[Dict]: Список команд с их участниками
        Формат:
        [
            {
                'team_id': 1,
                'team_name': 'Team A',
                'team_code': 'ABC123',
                'participants': [
                    {'name': 'Иван Иванов', 'is_leader': 1, 'telegram_id': 123},
                    {'name': 'Пётр Петров', 'is_leader': 0, 'telegram_id': 456},
                ]
            },
            ...
        ]
    """
    async with get_db_connection(db_path) as db:
        # Получаем все команды
        teams_cursor = await db.execute(
            "SELECT id, name, code FROM teams ORDER BY created_at"
        )
        teams = await teams_cursor.fetchall()

        result = []
        for team in teams:
            team_dict = dict(team)
            # Получаем участников команды
            participants_cursor = await db.execute(
                "SELECT first_name, last_name, is_leader, telegram_id "
                "FROM participants WHERE team_id = ? ORDER BY is_leader DESC, created_at",
                (team_dict['id'],)
            )
            participants = await participants_cursor.fetchall()

            result.append({
                'team_id': team_dict['id'],
                'team_name': team_dict['name'],
                'team_code': team_dict['code'],
                'participants': [
                    {
                        'name': f"{p['first_name']} {p['last_name']}",
                        'is_leader': p['is_leader'],
                        'telegram_id': p['telegram_id']
                    }
                    for p in participants
                ]
            })

        # Получаем участников без команды
        orphaned_cursor = await db.execute(
            "SELECT first_name, last_name, telegram_id "
            "FROM participants WHERE team_id IS NULL ORDER BY created_at"
        )
        orphaned = await orphaned_cursor.fetchall()

        if orphaned:
            result.append({
                'team_id': None,
                'team_name': 'Без команды',
                'team_code': None,
                'participants': [
                    {
                        'name': f"{p['first_name']} {p['last_name']}",
                        'is_leader': 0,
                        'telegram_id': p['telegram_id']
                    }
                    for p in orphaned
                ]
            })

        return result


async def get_team_member_count(db_path: str, team_id: int) -> int:
    """
    Получает количество участников в команде.

    Args:
        db_path: Путь к БД
        team_id: ID команды

    Returns:
        int: Количество участников в команде
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT COUNT(*) as count FROM participants WHERE team_id = ?",
            (team_id,)
        )
        row = await cursor.fetchone()
        return row['count'] if row else 0


async def get_stats(db_path: str) -> Dict[str, int]:
    """
    Получает статистику регистраций.

    Returns:
        Dict: {'teams': количество команд, 'participants': количество участников}
    """
    async with get_db_connection(db_path) as db:
        teams_cursor = await db.execute("SELECT COUNT(*) as count FROM teams")
        teams_row = await teams_cursor.fetchone()
        teams_count = teams_row['count'] if teams_row else 0

        participants_cursor = await db.execute("SELECT COUNT(*) as count FROM participants")
        participants_row = await participants_cursor.fetchone()
        participants_count = participants_row['count'] if participants_row else 0

        return {
            'teams': teams_count,
            'participants': participants_count
        }


async def get_all_telegram_ids(db_path: str) -> List[int]:
    """
    Получает все Telegram ID зарегистрированных участников.

    Args:
        db_path: Путь к БД

    Returns:
        List[int]: Список Telegram ID всех участников
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT telegram_id FROM participants ORDER BY created_at"
        )
        rows = await cursor.fetchall()
        return [row['telegram_id'] for row in rows]


# === НАСТРОЙКИ ===

async def get_setting(db_path: str, key: str) -> Optional[str]:
    """
    Получает значение настройки по ключу.

    Args:
        db_path: Путь к БД
        key: Ключ настройки

    Returns:
        Optional[str]: Значение настройки или None
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,)
        )
        row = await cursor.fetchone()
        return row['value'] if row else None


async def set_setting(db_path: str, key: str, value: str) -> bool:
    """
    Устанавливает значение настройки.

    Args:
        db_path: Путь к БД
        key: Ключ настройки
        value: Значение настройки

    Returns:
        bool: True если успешно
    """
    async with get_db_connection(db_path) as db:
        await db.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (key, value)
        )
        return True


async def is_registration_enabled(db_path: str) -> bool:
    """
    Проверяет, включена ли регистрация.

    Returns:
        bool: True если регистрация включена
    """
    value = await get_setting(db_path, 'registration_enabled')
    return value == '1' if value else True


# === ЗАДАНИЯ ===

async def create_task(db_path: str, title: str, description: str) -> int:
    """
    Создаёт новое задание.

    Args:
        db_path: Путь к БД
        title: Название задания
        description: Описание задания

    Returns:
        int: ID созданного задания
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "INSERT INTO tasks (title, description, is_active) VALUES (?, ?, 1)",
            (title, description)
        )
        return cursor.lastrowid


async def get_task_by_id(db_path: str, task_id: int) -> Optional[Dict[str, Any]]:
    """
    Получает задание по ID.

    Args:
        db_path: Путь к БД
        task_id: ID задания

    Returns:
        Optional[Dict]: Данные задания или None
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, title, description, is_active, created_at FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_all_active_tasks(db_path: str) -> List[Dict[str, Any]]:
    """
    Получает все активные задания.

    Returns:
        List[Dict]: Список активных заданий
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, title, description, is_active, created_at FROM tasks WHERE is_active = 1 ORDER BY created_at DESC"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def get_all_tasks(db_path: str) -> List[Dict[str, Any]]:
    """
    Получает все задания (включая неактивные).

    Returns:
        List[Dict]: Список всех заданий
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, title, description, is_active, created_at FROM tasks ORDER BY created_at DESC"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def deactivate_task(db_path: str, task_id: int) -> bool:
    """
    Деактивирует задание.

    Args:
        db_path: Путь к БД
        task_id: ID задания

    Returns:
        bool: True если успешно
    """
    async with get_db_connection(db_path) as db:
        await db.execute(
            "UPDATE tasks SET is_active = 0 WHERE id = ?",
            (task_id,)
        )
        return True


async def activate_task(db_path: str, task_id: int) -> bool:
    """
    Активирует задание.

    Args:
        db_path: Путь к БД
        task_id: ID задания

    Returns:
        bool: True если успешно
    """
    async with get_db_connection(db_path) as db:
        await db.execute(
            "UPDATE tasks SET is_active = 1 WHERE id = ?",
            (task_id,)
        )
        return True


# === ПРИНЯТИЕ ЗАДАНИЙ ===

async def submit_task(
    db_path: str,
    task_id: int,
    participant_id: int,
    submission_text: Optional[str] = None,
    submission_file_id: Optional[str] = None
) -> int:
    """
    Отправляет решение задания.

    Args:
        db_path: Путь к БД
        task_id: ID задания
        participant_id: ID участника
        submission_text: Текст решения
        submission_file_id: ID файла в Telegram

    Returns:
        int: ID отправленного решения
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "INSERT OR REPLACE INTO task_submissions (task_id, participant_id, submission_text, submission_file_id, status, submitted_at) "
            "VALUES (?, ?, ?, ?, 'pending', CURRENT_TIMESTAMP)",
            (task_id, participant_id, submission_text, submission_file_id)
        )
        return cursor.lastrowid


async def get_participant_submission(
    db_path: str,
    task_id: int,
    participant_id: int
) -> Optional[Dict[str, Any]]:
    """
    Получает решение участника для конкретного задания.

    Args:
        db_path: Путь к БД
        task_id: ID задания
        participant_id: ID участника

    Returns:
        Optional[Dict]: Данные решения или None
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, task_id, participant_id, submission_text, submission_file_id, status, submitted_at "
            "FROM task_submissions WHERE task_id = ? AND participant_id = ?",
            (task_id, participant_id)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_task_submissions(db_path: str, task_id: int) -> List[Dict[str, Any]]:
    """
    Получает все решения для задания.

    Args:
        db_path: Путь к БД
        task_id: ID задания

    Returns:
        List[Dict]: Список решений
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT ts.id, ts.task_id, ts.participant_id, ts.submission_text, ts.submission_file_id, "
            "ts.status, ts.submitted_at, p.first_name, p.last_name, p.telegram_id "
            "FROM task_submissions ts "
            "JOIN participants p ON ts.participant_id = p.id "
            "WHERE ts.task_id = ? ORDER BY ts.submitted_at DESC",
            (task_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def get_participant_id_by_telegram_id(db_path: str, telegram_id: int) -> Optional[int]:
    """
    Получает ID участника по Telegram ID.

    Args:
        db_path: Путь к БД
        telegram_id: Telegram ID пользователя

    Returns:
        Optional[int]: ID участника или None
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id FROM participants WHERE telegram_id = ?",
            (telegram_id,)
        )
        row = await cursor.fetchone()
        return row['id'] if row else None


# === ФИНАЛЬНЫЕ ЗАДАНИЯ КОМАНД ===

async def submit_final_project(
    db_path: str,
    team_id: int,
    participant_id: int,
    submission_url: str
) -> int:
    """
    Отправляет финальный проект команды.

    Args:
        db_path: Путь к БД
        team_id: ID команды
        participant_id: ID участника, который отправил
        submission_url: URL финального проекта

    Returns:
        int: ID отправленного финального проекта
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "INSERT OR REPLACE INTO final_submissions (team_id, participant_id, submission_url, submitted_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            (team_id, participant_id, submission_url)
        )
        return cursor.lastrowid


async def get_final_submission_by_team(db_path: str, team_id: int) -> Optional[Dict[str, Any]]:
    """
    Получает финальный проект команды.

    Args:
        db_path: Путь к БД
        team_id: ID команды

    Returns:
        Optional[Dict]: Данные финального проекта или None
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT id, team_id, participant_id, submission_url, submitted_at "
            "FROM final_submissions WHERE team_id = ?",
            (team_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_all_final_submissions(db_path: str) -> List[Dict[str, Any]]:
    """
    Получает все финальные проекты всех команд.

    Returns:
        List[Dict]: Список всех финальных проектов с информацией о команде и участнике
    """
    async with get_db_connection(db_path) as db:
        cursor = await db.execute(
            "SELECT fs.id, fs.team_id, fs.participant_id, fs.submission_url, fs.submitted_at, "
            "t.name as team_name, t.code as team_code, "
            "p.first_name, p.last_name, p.telegram_id "
            "FROM final_submissions fs "
            "JOIN teams t ON fs.team_id = t.id "
            "JOIN participants p ON fs.participant_id = p.id "
            "ORDER BY fs.submitted_at DESC"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
