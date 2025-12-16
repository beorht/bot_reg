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
