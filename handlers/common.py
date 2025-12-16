from telegram import Update
from telegram.ext import ContextTypes
import logging

logger = logging.getLogger(__name__)


def get_user_info(update: Update) -> str:
    """
    Форматирует информацию о пользователе для логов.

    Returns:
        str: Строка вида "ID:123456 (@username) Имя Фамилия"
    """
    user = update.effective_user
    username = f"@{user.username}" if user.username else "no_username"
    full_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or "no_name"
    return f"ID:{user.id} ({username}) {full_name}"


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /help - показывает справку.
    """
    logger.info(f"[HELP] Запрос справки от: {get_user_info(update)}")

    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])
    is_admin = user_id in admin_ids

    help_text = """
<b>Доступные команды:</b>

/start - Начать регистрацию на хакатон
/cancel - Отменить текущую регистрацию
/help - Показать эту справку

Для регистрации используйте команду /start и следуйте инструкциям бота.
"""

    if is_admin:
        help_text += """
<b>Команды администратора:</b>

/admin - Просмотр всех регистраций
/broadcast - Рассылка сообщения всем зарегистрированным участникам
/cancel_broadcast - Отменить текущую рассылку
"""

    await update.message.reply_text(help_text, parse_mode='HTML')
