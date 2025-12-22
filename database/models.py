import aiosqlite
from contextlib import asynccontextmanager


# SQL для создания таблиц
CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    code TEXT UNIQUE NOT NULL,
    leader_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS participants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    team_id INTEGER,
    is_leader INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS task_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    participant_id INTEGER NOT NULL,
    submission_text TEXT,
    submission_file_id TEXT,
    status TEXT DEFAULT 'pending',
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (participant_id) REFERENCES participants(id) ON DELETE CASCADE,
    UNIQUE(task_id, participant_id)
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS final_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id INTEGER NOT NULL,
    participant_id INTEGER NOT NULL,
    submission_url TEXT NOT NULL,
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
    FOREIGN KEY (participant_id) REFERENCES participants(id) ON DELETE CASCADE,
    UNIQUE(team_id)
);

CREATE INDEX IF NOT EXISTS idx_team_code ON teams(code);
CREATE INDEX IF NOT EXISTS idx_telegram_id ON participants(telegram_id);
CREATE INDEX IF NOT EXISTS idx_team_id ON participants(team_id);
CREATE INDEX IF NOT EXISTS idx_task_id ON task_submissions(task_id);
CREATE INDEX IF NOT EXISTS idx_participant_id ON task_submissions(participant_id);
CREATE INDEX IF NOT EXISTS idx_final_team_id ON final_submissions(team_id);

INSERT OR IGNORE INTO settings (key, value) VALUES ('registration_enabled', '1');
"""


async def initialize_database(db_path: str):
    """
    Инициализирует базу данных, создавая таблицы если они не существуют.

    Args:
        db_path: Путь к файлу базы данных SQLite
    """
    async with aiosqlite.connect(db_path) as db:
        await db.executescript(CREATE_TABLES_SQL)
        await db.commit()


@asynccontextmanager
async def get_db_connection(db_path: str):
    """
    Async context manager для подключения к базе данных.

    Args:
        db_path: Путь к файлу базы данных

    Yields:
        aiosqlite.Connection: Подключение к БД с включённым row_factory

    Example:
        async with get_db_connection(db_path) as db:
            cursor = await db.execute("SELECT * FROM teams")
            rows = await cursor.fetchall()
    """
    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row
    try:
        yield conn
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        await conn.close()
