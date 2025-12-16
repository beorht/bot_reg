# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Telegram bot for registering students to a hackathon. The bot is written in Python 3.11+ and handles team-based registration with designated team leaders.

### Registration Flow

1. **User enters full name** (first name and last name in one message, separated by space)
2. **Role selection**: User chooses whether they are a team leader or team member
   - **Team Leader**: Receives a special 6-digit numeric team code and is prompted to enter team name
   - **Team Member**: Must enter the team code received from their team leader
3. **Team size limit**: Maximum 5 participants per team (including the leader)
4. **Admin functions**: Administrators (identified by Telegram ID) can view all registration data directly in Telegram

## Development Setup

This project uses **UV** for dependency management and **python-telegram-bot** for the Telegram bot implementation.

```bash
# Install UV (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Add dependencies
uv add python-telegram-bot

# Sync dependencies (after cloning)
uv sync

# Run the bot
uv run python main.py
```

## Project Configuration

- **Python version**: 3.11+ (specified in .python-version)
- **Package manager**: UV (extremely fast Rust-based package manager)
- **Bot library**: python-telegram-bot (async Telegram Bot API wrapper)

## Architecture Notes

### Conversation Flow with ConversationHandler

The registration process is a multi-step conversation that should use `ConversationHandler` from `telegram.ext`:

**State definitions:**
```python
# Define conversation states
FULLNAME, ROLE_CHOICE, TEAM_NAME, TEAM_CODE = range(4)

# Team size limit
MAX_TEAM_SIZE = 5
```

**Handler structure:**
- **Entry point**: `/start` command initiates registration
- **States**:
  - `FULLNAME`: Collects full name (first name and last name separated by space)
  - `ROLE_CHOICE`: Presents inline keyboard (Team Leader / Team Member)
  - `TEAM_NAME`: If leader, collect team name and generate unique 6-digit numeric code
  - `TEAM_CODE`: If member, validate code, check team capacity, and join team
- **Fallbacks**: `/cancel` command to exit registration

**Important ConversationHandler settings:**
- `per_user=True`: Each user has independent conversation state
- `per_chat=True`: Separate conversations in different chats
- `persistent=True`: Save conversation state across bot restarts
- `conversation_timeout`: Auto-cancel inactive registrations

### Implementation Considerations

- **Team code generation**: 6-digit numeric codes only (e.g., "837429") with collision checking
- **Team size limit**: Maximum 5 participants per team, checked before joining
- **Full name input**: First name and last name in one message, validated and split automatically
- **Admin IDs**: Store in environment variable or config file (never hardcode)
- **Data persistence**: Use SQLite for simple deployment or PostgreSQL for production
- **Async/await**: All bot handlers must be async functions
- **Error handling**: Add error handler to Application for graceful failure recovery
- **Validation**: Verify team codes exist and team is not full before allowing members to join
