# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Telegram bot for managing hackathon student registration with team-based organization, task management, and admin capabilities. Written in Python 3.11+ using python-telegram-bot library with SQLite persistence.

## Development Setup

```bash
# Install UV package manager (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Sync dependencies
uv sync

# Configure environment (copy and edit .env.example)
cp .env.example .env
# Edit .env with your BOT_TOKEN and ADMIN_IDS

# Run the bot
uv run python main.py
```

## Project Structure

```
bot_reg/
├── main.py                 # Application entry point, handler registration
├── database/
│   ├── models.py          # Schema definitions, DB initialization
│   └── queries.py         # Database operations (CRUD)
├── handlers/
│   ├── registration.py    # ConversationHandler for team registration flow
│   ├── admin.py          # Admin commands (view data, broadcast, toggle registration)
│   ├── tasks.py          # Task management system (create, submit, view)
│   ├── final_submission.py # Final project submission handler
│   └── common.py         # Shared commands (/help, /cancel)
└── utils/
    ├── config.py         # Load and validate .env configuration
    ├── validators.py     # Input validation (names, team codes, URLs)
    └── team_code.py      # Generate unique 6-digit numeric team codes
```

## Core Architecture

### Database Schema

Six main tables managed via aiosqlite:

1. **teams** - Team information with unique 6-digit codes
2. **participants** - User registrations linked to teams
3. **tasks** - Admin-created assignments for participants
4. **task_submissions** - Participant solutions (text/file) with UNIQUE constraint per (task_id, participant_id)
5. **final_submissions** - Team final projects (URLs) with UNIQUE constraint per team_id
6. **settings** - Key-value pairs (e.g., `registration_enabled`)

All database operations use `get_db_connection()` context manager from `database/models.py` for automatic transaction handling (commit on success, rollback on error).

### Registration Flow (ConversationHandler)

**States:** `FULLNAME → ROLE_CHOICE → TEAM_NAME|TEAM_CODE → END`

1. **FULLNAME**: Validate space-separated first/last name via `validators.validate_full_name()`
2. **ROLE_CHOICE**: Inline keyboard (Team Leader / Team Member)
   - **Team Leader path**: Collect team name → generate unique 6-digit code via `team_code.generate_unique_team_code()` → create team and participant in DB
   - **Team Member path**: Request team code → validate via `validators.validate_team_code()` → check team capacity (MAX_TEAM_SIZE=3) → add to team

**Key checks:**
- Registration toggle (`queries.is_registration_enabled()`)
- Existing user detection (`queries.get_participant_by_telegram_id()`)
- Team capacity enforcement before joining

### Task System

Two parallel ConversationHandlers:

1. **Create Task** (admin only): `/create_task` → title input → description input → save to DB
2. **Submit Solution** (participants): Inline button → text/file upload → upsert to `task_submissions`

Participants view tasks via inline keyboards (`/tasks`), admin reviews submissions via `/task_submissions <task_id>`.

### Final Project Submission System

ConversationHandler for team final project submission:

**Flow:** `/final` → inline button → URL input (validated) → save to DB → notify all admins

**Features:**
- Only registered participants in teams can submit
- **ONE-TIME submission per team** (no updates allowed - enforced in code)
- **DEADLINE enforcement**: Configurable via `FINAL_SUBMISSION_DEADLINE` in `.env`
  - Submissions blocked after deadline with user-friendly message
  - Countdown timer displayed in all final project messages (format: "X дн. Y ч. Z мин.")
  - Deadline shown in format: "DD.MM.YYYY в HH:MM"
- Command `/final` shows inline button "📤 Отправить итоговый проект" if not yet submitted
- If already submitted, shows error message with existing URL
- If deadline passed, shows "Прием итоговых проектов завершен" message
- URL validation via `validators.validate_url()` (requires http:// or https://)
- Automatic notification to all admins with team name, submitter info, and project URL
- Admin command `/final_projects` shows all submissions with team details
- No cancel functionality - submission is final once completed

### Admin System

Access control via `context.bot_data['admin_ids']` (loaded from .env `ADMIN_IDS` on startup).

**Admin-only commands:**
- `/admin` - Export all registration data
- `/broadcast` - Send message to all registered participants
- `/toggle_registration` - Enable/disable new registrations
- `/create_task` - Create assignments
- `/list_tasks_admin` - View all tasks (including inactive)
- `/task_submissions <id>` - View submissions for specific task
- `/final_projects` - View all final project submissions from teams

### Configuration and Logging

**Configuration (`utils/config.py`):**
- Loads from `.env` file via python-dotenv
- Required: `BOT_TOKEN`
- Optional:
  - `ADMIN_IDS` (comma-separated)
  - `DATABASE_PATH` (default: `registration.db`)
  - `LOG_FILE_PATH` (default: `logs/bot.log`)
  - `FINAL_SUBMISSION_DEADLINE` (format: `YYYY-MM-DD HH:MM`, e.g., `2025-12-22 15:00`)
- Stored in `application.bot_data['config']` for handler access

**Logging:**
- Dual output: console (StreamHandler) + rotating file (RotatingFileHandler, 10MB max, 5 backups)
- Format: `%(asctime)s - %(name)s - %(levelname)s - %(message)s`
- All handlers log user actions with `get_user_info()` helper (returns "ID:123 (@username) Name")

## Running the Bot

```bash
# Start bot
uv run python main.py

# Check logs
tail -f logs/bot.log
```

Bot runs in polling mode (`application.run_polling()`). Database initialization happens in `post_init()` callback.

## Important Implementation Details

- **Async everywhere**: All handlers and DB operations use async/await
- **Team codes**: Exactly 6 digits (e.g., "482917"), normalized by stripping whitespace
- **Team size limit**: Currently 3 (constant `MAX_TEAM_SIZE` in `handlers/registration.py`)
- **Error handling**: Global `error_handler()` logs errors and sends user-friendly messages
- **File uploads**: Task submissions support both text and file attachments (stored as Telegram `file_id`)
- **Inline keyboards**: Used extensively for user interactions (role selection, task browsing, final project submission)
- **ConversationHandler pattern**: Each multi-step flow (registration, broadcast, create task, submit task, final project) uses separate ConversationHandler with dedicated states
- **Database transactions**: Auto-managed via context manager - errors trigger rollback
- **Final project enforcement**: ONE-TIME submission enforced via DB UNIQUE constraint on team_id and code-level checks in `start_final_submission()`

## Common Development Tasks

### Adding a new database table

1. Update `CREATE_TABLES_SQL` in `database/models.py`
2. Add query functions in `database/queries.py`
3. Database auto-initializes on next bot startup

### Adding a new admin command

1. Create handler function in `handlers/admin.py` with admin_ids check:
   ```python
   if user_id not in context.bot_data.get('admin_ids', []):
       return
   ```
2. Register in `main.py` via `application.add_handler(CommandHandler(...))`

### Modifying registration flow

Edit `handlers/registration.py` - all validation logic uses functions from `utils/validators.py`. Update state constants if adding new steps.

### Changing team size limit

Modify `MAX_TEAM_SIZE` constant in `handlers/registration.py` (currently 3, README mentions 5 but code uses 3).
