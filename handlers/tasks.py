from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)
import logging

from database import queries

logger = logging.getLogger(__name__)

# Состояния для ConversationHandler создания задания
CREATE_TASK_TITLE, CREATE_TASK_DESCRIPTION = range(2)

# Состояния для ConversationHandler отправки решения
SUBMIT_TASK_SOLUTION = 0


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


# === АДМИНСКИЕ ОБРАБОТЧИКИ ===

async def start_create_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Начало процесса создания задания (только для админов).
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    logger.info(f"[CREATE_TASK] Попытка создать задание: {get_user_info(update)}")

    # Проверка прав доступа
    if user_id not in admin_ids:
        logger.warning(f"[CREATE_TASK] Отказ в доступе (не в списке админов): {get_user_info(update)}")
        await update.message.reply_text(
            "У вас нет доступа к этой команде."
        )
        return ConversationHandler.END

    logger.info(f"[CREATE_TASK] Доступ разрешён: {get_user_info(update)}")

    await update.message.reply_text(
        "📝 <b>Создание нового задания</b>\n\n"
        "Введите название задания или используйте /cancel_task для отмены:",
        parse_mode='HTML'
    )

    return CREATE_TASK_TITLE


async def handle_task_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Получает название задания и запрашивает описание.
    """
    title = update.message.text.strip()

    if not title or len(title) < 3:
        await update.message.reply_text(
            "Название задания слишком короткое. Введите название (минимум 3 символа):"
        )
        return CREATE_TASK_TITLE

    if len(title) > 200:
        await update.message.reply_text(
            "Название задания слишком длинное. Введите название (максимум 200 символов):"
        )
        return CREATE_TASK_TITLE

    context.user_data['task_title'] = title
    logger.info(f"[CREATE_TASK] Название задания: '{title}' от {get_user_info(update)}")

    await update.message.reply_text(
        f"Название: <b>{title}</b>\n\n"
        f"Теперь введите описание задания:",
        parse_mode='HTML'
    )

    return CREATE_TASK_DESCRIPTION


async def handle_task_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Получает описание задания и создаёт его в БД.
    """
    description = update.message.text.strip()

    if not description or len(description) < 10:
        await update.message.reply_text(
            "Описание задания слишком короткое. Введите описание (минимум 10 символов):"
        )
        return CREATE_TASK_DESCRIPTION

    title = context.user_data.get('task_title')
    db_path = context.bot_data.get('db_path')

    try:
        task_id = await queries.create_task(db_path, title, description)
        logger.info(
            f"[CREATE_TASK] Создано задание ID={task_id}, название='{title}' "
            f"пользователем {get_user_info(update)}"
        )

        await update.message.reply_text(
            f"✅ <b>Задание создано!</b>\n\n"
            f"ID: {task_id}\n"
            f"Название: {title}\n\n"
            f"Участники могут просмотреть его командой /tasks",
            parse_mode='HTML'
        )

        context.user_data.clear()
        return ConversationHandler.END

    except Exception as e:
        logger.error(f"[CREATE_TASK] Ошибка создания задания: {e}", exc_info=True)
        await update.message.reply_text(
            "Произошла ошибка при создании задания. Попробуйте снова или используйте /cancel_task."
        )
        return CREATE_TASK_DESCRIPTION


async def cancel_create_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Отмена создания задания.
    """
    logger.info(f"[CREATE_TASK] Отменено пользователем {get_user_info(update)}")
    context.user_data.clear()
    await update.message.reply_text("Создание задания отменено.")
    return ConversationHandler.END


async def list_all_tasks_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает все задания для админа (включая неактивные).
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    if user_id not in admin_ids:
        await update.message.reply_text("У вас нет доступа к этой команде.")
        return

    db_path = context.bot_data.get('db_path')
    tasks = await queries.get_all_tasks(db_path)

    if not tasks:
        await update.message.reply_text("Нет созданных заданий.")
        return

    message = "<b>📋 Все задания:</b>\n\n"

    for task in tasks:
        status = "✅ Активно" if task['is_active'] else "❌ Неактивно"
        message += (
            f"<b>ID {task['id']}</b>: {task['title']}\n"
            f"Статус: {status}\n"
            f"Описание: {task['description'][:100]}...\n\n"
        )

    await update.message.reply_text(message, parse_mode='HTML')


async def view_task_submissions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Просмотр решений для конкретного задания.
    Использование: /task_submissions <task_id>
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    if user_id not in admin_ids:
        await update.message.reply_text("У вас нет доступа к этой команде.")
        return

    # Получаем task_id из аргументов команды
    if not context.args or len(context.args) != 1:
        await update.message.reply_text(
            "Использование: /task_submissions <task_id>\n"
            "Пример: /task_submissions 1"
        )
        return

    try:
        task_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Неверный формат ID задания.")
        return

    db_path = context.bot_data.get('db_path')

    # Проверяем существование задания
    task = await queries.get_task_by_id(db_path, task_id)
    if not task:
        await update.message.reply_text(f"Задание с ID {task_id} не найдено.")
        return

    # Получаем все решения
    submissions = await queries.get_task_submissions(db_path, task_id)

    if not submissions:
        await update.message.reply_text(
            f"<b>Задание:</b> {task['title']}\n\n"
            f"Пока нет отправленных решений.",
            parse_mode='HTML'
        )
        return

    message = f"<b>📊 Решения для задания:</b> {task['title']}\n\n"

    for i, sub in enumerate(submissions, 1):
        message += (
            f"{i}. <b>{sub['first_name']} {sub['last_name']}</b> "
            f"(ID: {sub['telegram_id']})\n"
            f"Статус: {sub['status']}\n"
        )
        if sub['submission_text']:
            message += f"Ответ: {sub['submission_text'][:100]}...\n"
        if sub['submission_file_id']:
            message += f"Прикреплен файл\n"
        message += f"Отправлено: {sub['submitted_at']}\n\n"

    await update.message.reply_text(message, parse_mode='HTML')


# === ОБРАБОТЧИКИ ДЛЯ УЧАСТНИКОВ ===

async def list_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает список активных заданий для участников.
    """
    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')

    # Проверяем, зарегистрирован ли пользователь
    participant = await queries.get_participant_by_telegram_id(db_path, user_id)
    if not participant:
        logger.warning(f"[TASKS] Незарегистрированный пользователь: {get_user_info(update)}")
        await update.message.reply_text(
            "Вы не зарегистрированы. Используйте /start для регистрации."
        )
        return

    logger.info(f"[TASKS] Запрос списка заданий от {get_user_info(update)}")

    tasks = await queries.get_all_active_tasks(db_path)

    if not tasks:
        await update.message.reply_text(
            "📋 Пока нет доступных заданий.\n\n"
            "Задания появятся позже."
        )
        return

    # Создаем inline клавиатуру с заданиями
    keyboard = []
    for task in tasks:
        # Проверяем, отправил ли участник решение
        participant_id = await queries.get_participant_id_by_telegram_id(db_path, user_id)
        submission = await queries.get_participant_submission(db_path, task['id'], participant_id)

        status_icon = "✅" if submission else "📝"
        button_text = f"{status_icon} {task['id']}. {task['title']}"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"view_task_{task['id']}")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "📋 <b>Доступные задания:</b>\n\n"
        "Нажмите на задание, чтобы просмотреть его детали.\n\n"
        "✅ - вы уже отправили решение\n"
        "📝 - решение еще не отправлено",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )


async def view_task_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик callback для просмотра конкретного задания.
    """
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')

    # Извлекаем task_id из callback_data
    task_id = int(query.data.split('_')[2])

    task = await queries.get_task_by_id(db_path, task_id)
    if not task:
        await query.edit_message_text("Задание не найдено.")
        return

    # Проверяем, есть ли уже решение от этого участника
    participant_id = await queries.get_participant_id_by_telegram_id(db_path, user_id)
    submission = await queries.get_participant_submission(db_path, task_id, participant_id)

    message = (
        f"<b>📝 {task['title']}</b>\n\n"
        f"{task['description']}\n\n"
    )

    if submission:
        message += (
            f"<b>Ваше решение:</b>\n"
            f"Статус: {submission['status']}\n"
        )
        if submission['submission_text']:
            message += f"Ответ: {submission['submission_text']}\n"
        if submission['submission_file_id']:
            message += f"Файл: прикреплен\n"
        message += f"Отправлено: {submission['submitted_at']}\n\n"

        keyboard = [[InlineKeyboardButton("🔄 Обновить решение", callback_data=f"submit_task_{task_id}")]]
    else:
        keyboard = [[InlineKeyboardButton("📤 Отправить решение", callback_data=f"submit_task_{task_id}")]]

    keyboard.append([InlineKeyboardButton("◀️ Назад к списку", callback_data="back_to_tasks")])
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(message, reply_markup=reply_markup, parse_mode='HTML')


async def back_to_tasks_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Возврат к списку заданий.
    """
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')

    tasks = await queries.get_all_active_tasks(db_path)

    if not tasks:
        await query.edit_message_text("Пока нет доступных заданий.")
        return

    keyboard = []
    for task in tasks:
        participant_id = await queries.get_participant_id_by_telegram_id(db_path, user_id)
        submission = await queries.get_participant_submission(db_path, task['id'], participant_id)

        status_icon = "✅" if submission else "📝"
        button_text = f"{status_icon} {task['id']}. {task['title']}"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"view_task_{task['id']}")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "📋 <b>Доступные задания:</b>\n\n"
        "Нажмите на задание, чтобы просмотреть его детали.\n\n"
        "✅ - вы уже отправили решение\n"
        "📝 - решение еще не отправлено",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )


async def start_submit_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Начало процесса отправки решения задания.
    """
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')

    # Извлекаем task_id из callback_data
    task_id = int(query.data.split('_')[2])

    # Проверяем существование задания
    task = await queries.get_task_by_id(db_path, task_id)
    if not task:
        await query.edit_message_text("Задание не найдено.")
        return ConversationHandler.END

    # Сохраняем task_id в контексте
    context.user_data['submit_task_id'] = task_id

    await query.edit_message_text(
        f"<b>📝 Отправка решения</b>\n\n"
        f"Задание: {task['title']}\n\n"
        f"Введите ваше решение (текст или отправьте файл).\n\n"
        f"Используйте /cancel_submit для отмены.",
        parse_mode='HTML'
    )

    logger.info(f"[SUBMIT_TASK] Начало отправки решения для задания {task_id} от {get_user_info(update)}")

    return SUBMIT_TASK_SOLUTION


async def handle_task_solution(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает решение задания (текст или файл).
    """
    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')
    task_id = context.user_data.get('submit_task_id')

    if not task_id:
        await update.message.reply_text("Ошибка: задание не найдено.")
        return ConversationHandler.END

    participant_id = await queries.get_participant_id_by_telegram_id(db_path, user_id)
    if not participant_id:
        await update.message.reply_text("Вы не зарегистрированы.")
        return ConversationHandler.END

    submission_text = None
    submission_file_id = None

    # Проверяем, что пришло: текст или файл
    if update.message.text:
        submission_text = update.message.text.strip()
    elif update.message.document:
        submission_file_id = update.message.document.file_id
        submission_text = "Решение в виде файла"
    elif update.message.photo:
        submission_file_id = update.message.photo[-1].file_id
        submission_text = "Решение в виде изображения"
    else:
        await update.message.reply_text(
            "Пожалуйста, отправьте текст или файл с решением."
        )
        return SUBMIT_TASK_SOLUTION

    try:
        # Отправляем решение
        await queries.submit_task(
            db_path,
            task_id,
            participant_id,
            submission_text,
            submission_file_id
        )

        logger.info(
            f"[SUBMIT_TASK] Решение отправлено для задания {task_id} "
            f"пользователем {get_user_info(update)}"
        )

        await update.message.reply_text(
            "✅ <b>Решение отправлено!</b>\n\n"
            "Ваше решение успешно сохранено.",
            parse_mode='HTML'
        )

        context.user_data.clear()
        return ConversationHandler.END

    except Exception as e:
        logger.error(f"[SUBMIT_TASK] Ошибка отправки решения: {e}", exc_info=True)
        await update.message.reply_text(
            "Произошла ошибка при отправке решения. Попробуйте снова."
        )
        return SUBMIT_TASK_SOLUTION


async def cancel_submit_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Отмена отправки решения.
    """
    logger.info(f"[SUBMIT_TASK] Отменено пользователем {get_user_info(update)}")
    context.user_data.clear()
    await update.message.reply_text("Отправка решения отменена.")
    return ConversationHandler.END


# === КОНСТРУКТОРЫ CONVERSATION HANDLERS ===

def create_task_conversation_handler() -> ConversationHandler:
    """
    Создаёт ConversationHandler для создания заданий (админы).
    """
    return ConversationHandler(
        entry_points=[CommandHandler('create_task', start_create_task)],
        states={
            CREATE_TASK_TITLE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_task_title)
            ],
            CREATE_TASK_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_task_description)
            ],
        },
        fallbacks=[CommandHandler('cancel_task', cancel_create_task)],
        name="create_task_conversation",
        persistent=False
    )


def create_submit_task_conversation_handler() -> ConversationHandler:
    """
    Создаёт ConversationHandler для отправки решения задания (участники).
    """
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(start_submit_task, pattern=r'^submit_task_\d+$')],
        states={
            SUBMIT_TASK_SOLUTION: [
                MessageHandler(
                    (filters.TEXT | filters.Document.ALL | filters.PHOTO) & ~filters.COMMAND,
                    handle_task_solution
                )
            ],
        },
        fallbacks=[CommandHandler('cancel_submit', cancel_submit_task)],
        name="submit_task_conversation",
        persistent=False
    )
