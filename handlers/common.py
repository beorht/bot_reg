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
/tasks - Просмотр доступных заданий
/cancel_submit - Отменить отправку решения
/final - Отправить итоговый проект команды
/help - Показать эту справку

Для регистрации используйте команду /start и следуйте инструкциям бота.
"""

    if is_admin:
        help_text += """
<b>Команды администратора:</b>

<b>Управление регистрацией:</b>
/admin - Просмотр всех регистраций
/toggle_registration - Включить/выключить регистрацию
/registration_status - Проверить статус регистрации

<b>Управление заданиями:</b>
/create_task - Создать новое задание
/cancel_task - Отменить создание задания
/list_tasks_admin - Просмотр всех заданий
/task_submissions <ID> - Просмотр решений для задания

<b>Финальные проекты:</b>
/final_projects - Просмотр всех финальных проектов команд

<b>Рассылка:</b>
/broadcast - Рассылка сообщения всем участникам
/cancel_broadcast - Отменить текущую рассылку
"""

    await update.message.reply_text(help_text, parse_mode='HTML')
