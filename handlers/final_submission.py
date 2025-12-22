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
from datetime import datetime

from database import queries
from utils.validators import validate_url

logger = logging.getLogger(__name__)

# Состояние для ConversationHandler отправки финального проекта
FINAL_PROJECT_URL = 0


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


def format_time_remaining(deadline: datetime) -> str:
    """
    Форматирует оставшееся время до дедлайна.

    Args:
        deadline: Дата и время дедлайна

    Returns:
        str: Отформатированная строка с оставшимся временем
    """
    now = datetime.now()
    remaining = deadline - now

    if remaining.total_seconds() <= 0:
        return "⏰ Время истекло!"

    days = remaining.days
    hours, remainder = divmod(remaining.seconds, 3600)
    minutes, _ = divmod(remainder, 60)

    parts = []
    if days > 0:
        parts.append(f"{days} дн.")
    if hours > 0:
        parts.append(f"{hours} ч.")
    if minutes > 0:
        parts.append(f"{minutes} мин.")

    if not parts:
        return "⏰ Менее минуты!"

    return "⏰ Осталось: " + " ".join(parts)


async def show_final_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает меню финального проекта с кнопкой отправки.
    """
    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')
    deadline = context.bot_data.get('final_deadline')

    logger.info(f"[FINAL_MENU] Открытие меню финального проекта: {get_user_info(update)}")

    # Проверка, зарегистрирован ли пользователь
    participant = await queries.get_participant_by_telegram_id(db_path, user_id)
    if not participant:
        logger.warning(f"[FINAL_MENU] Пользователь не зарегистрирован: {get_user_info(update)}")
        await update.message.reply_text(
            "⚠️ Вы не зарегистрированы в системе.\n"
            "Пожалуйста, сначала пройдите регистрацию с помощью команды /start"
        )
        return

    # Проверка, состоит ли пользователь в команде
    if not participant['team_id']:
        logger.warning(f"[FINAL_MENU] Пользователь не в команде: {get_user_info(update)}")
        await update.message.reply_text(
            "⚠️ Вы не состоите в команде.\n"
            "Финальный проект может отправить только участник команды."
        )
        return

    # Получаем информацию о команде
    team = await queries.get_team_by_id(db_path, participant['team_id'])
    if not team:
        logger.error(f"[FINAL_MENU] Команда не найдена для участника: {get_user_info(update)}")
        await update.message.reply_text(
            "❌ Ошибка: команда не найдена. Обратитесь к администратору."
        )
        return

    # Проверка дедлайна
    if deadline and datetime.now() > deadline:
        logger.warning(f"[FINAL_MENU] Попытка отправки после дедлайна: {get_user_info(update)}")
        await update.message.reply_text(
            f"🔒 <b>Прием итоговых проектов завершен</b>\n\n"
            f"Дедлайн: {deadline.strftime('%d.%m.%Y в %H:%M')}\n\n"
            f"К сожалению, время для отправки итоговых проектов истекло.\n"
            f"Обратитесь к администраторам, если у вас возникли вопросы.",
            parse_mode='HTML'
        )
        return

    # Проверяем, есть ли уже отправленный проект
    existing_submission = await queries.get_final_submission_by_team(db_path, team['id'])

    if existing_submission:
        # Проект уже отправлен
        logger.info(f"[FINAL_MENU] Проект уже отправлен командой '{team['name']}'")

        # Формируем сообщение о статусе
        status_msg = (
            f"✅ <b>Финальный проект уже отправлен</b>\n\n"
            f"Команда: <b>{team['name']}</b>\n"
            f"Ссылка: {existing_submission['submission_url']}\n\n"
            f"⚠️ Повторная отправка невозможна. Если вам нужно изменить проект, "
            f"обратитесь к администраторам."
        )

        # Добавляем таймер если есть дедлайн
        if deadline:
            status_msg += f"\n\n{format_time_remaining(deadline)}\nДедлайн: {deadline.strftime('%d.%m.%Y в %H:%M')}"

        await update.message.reply_text(status_msg, parse_mode='HTML')
    else:
        # Проект еще не отправлен - показываем кнопку
        logger.info(f"[FINAL_MENU] Показ кнопки отправки для команды '{team['name']}'")
        keyboard = [
            [InlineKeyboardButton("📤 Отправить итоговый проект", callback_data='submit_final_project')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        # Формируем сообщение
        msg = (
            f"🎯 <b>Финальный проект</b>\n\n"
            f"Команда: <b>{team['name']}</b>\n\n"
            f"Когда ваша команда завершит работу над проектом, "
            f"нажмите кнопку ниже для отправки ссылки.\n\n"
            f"⚠️ <b>Важно:</b> Отправить проект можно только <b>один раз</b>!"
        )

        # Добавляем таймер если есть дедлайн
        if deadline:
            msg += f"\n\n{format_time_remaining(deadline)}\nДедлайн: {deadline.strftime('%d.%m.%Y в %H:%M')}"

        await update.message.reply_text(
            msg,
            parse_mode='HTML',
            reply_markup=reply_markup
        )


async def start_final_submission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Начало процесса отправки финального проекта (вызывается через кнопку).
    """
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')
    deadline = context.bot_data.get('final_deadline')

    logger.info(f"[FINAL_SUBMISSION] Попытка отправить финальный проект: {get_user_info(update)}")

    # Проверка дедлайна
    if deadline and datetime.now() > deadline:
        logger.warning(f"[FINAL_SUBMISSION] Попытка отправки после дедлайна: {get_user_info(update)}")
        await query.edit_message_text(
            f"🔒 <b>Прием итоговых проектов завершен</b>\n\n"
            f"Дедлайн: {deadline.strftime('%d.%m.%Y в %H:%M')}\n\n"
            f"К сожалению, время для отправки итоговых проектов истекло.\n"
            f"Обратитесь к администраторам, если у вас возникли вопросы.",
            parse_mode='HTML'
        )
        return ConversationHandler.END

    # Проверка, зарегистрирован ли пользователь
    participant = await queries.get_participant_by_telegram_id(db_path, user_id)
    if not participant:
        logger.warning(f"[FINAL_SUBMISSION] Пользователь не зарегистрирован: {get_user_info(update)}")
        await query.edit_message_text(
            "⚠️ Вы не зарегистрированы в системе.\n"
            "Пожалуйста, сначала пройдите регистрацию с помощью команды /start"
        )
        return ConversationHandler.END

    # Проверка, состоит ли пользователь в команде
    if not participant['team_id']:
        logger.warning(f"[FINAL_SUBMISSION] Пользователь не в команде: {get_user_info(update)}")
        await query.edit_message_text(
            "⚠️ Вы не состоите в команде.\n"
            "Финальный проект может отправить только участник команды."
        )
        return ConversationHandler.END

    # Получаем информацию о команде
    team = await queries.get_team_by_id(db_path, participant['team_id'])
    if not team:
        logger.error(f"[FINAL_SUBMISSION] Команда не найдена для участника: {get_user_info(update)}")
        await query.edit_message_text(
            "❌ Ошибка: команда не найдена. Обратитесь к администратору."
        )
        return ConversationHandler.END

    # Проверяем, есть ли уже отправленный проект
    existing_submission = await queries.get_final_submission_by_team(db_path, team['id'])

    if existing_submission:
        # ЗАПРЕЩАЕМ повторную отправку
        logger.warning(f"[FINAL_SUBMISSION] Попытка повторной отправки от команды '{team['name']}'")
        await query.edit_message_text(
            f"❌ <b>Проект уже отправлен</b>\n\n"
            f"Команда: <b>{team['name']}</b>\n"
            f"Ссылка: {existing_submission['submission_url']}\n\n"
            f"⚠️ Повторная отправка невозможна. Если вам нужно изменить проект, "
            f"обратитесь к администраторам.",
            parse_mode='HTML'
        )
        return ConversationHandler.END

    # Сохраняем данные для следующего шага
    context.user_data['team_id'] = team['id']
    context.user_data['team_name'] = team['name']
    context.user_data['participant_id'] = participant['id']

    logger.info(f"[FINAL_SUBMISSION] Отправка финального проекта команды '{team['name']}': {get_user_info(update)}")

    # Формируем сообщение
    msg = (
        f"🎯 <b>Отправка финального проекта</b>\n\n"
        f"Команда: <b>{team['name']}</b>\n\n"
        f"Отправьте ссылку на ваш финальный проект (формат: http://... или https://...).\n\n"
        f"⚠️ <b>Внимание:</b> Отправить можно только один раз!"
    )

    # Добавляем таймер если есть дедлайн
    if deadline:
        msg += f"\n\n{format_time_remaining(deadline)}\nДедлайн: {deadline.strftime('%d.%m.%Y в %H:%M')}"

    await query.edit_message_text(msg, parse_mode='HTML')

    return FINAL_PROJECT_URL


async def handle_final_url(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает отправленный URL финального проекта.
    """
    url = update.message.text.strip()
    db_path = context.bot_data.get('db_path')
    admin_ids = context.bot_data.get('admin_ids', [])

    logger.info(f"[FINAL_SUBMISSION] Получен URL: '{url}' от {get_user_info(update)}")

    # Валидация URL
    is_valid, error_message = validate_url(url)
    if not is_valid:
        logger.warning(f"[FINAL_SUBMISSION] Невалидный URL: {error_message}")
        await update.message.reply_text(
            f"❌ {error_message}\n\n"
            f"Пожалуйста, отправьте корректную ссылку (например: https://github.com/username/project)"
        )
        return FINAL_PROJECT_URL

    # Получаем данные из контекста
    team_id = context.user_data.get('team_id')
    team_name = context.user_data.get('team_name')
    participant_id = context.user_data.get('participant_id')

    try:
        # Сохраняем финальный проект в БД
        submission_id = await queries.submit_final_project(
            db_path,
            team_id,
            participant_id,
            url
        )

        logger.info(f"[FINAL_SUBMISSION] Финальный проект сохранен (ID: {submission_id}) для команды '{team_name}'")

        # Отправляем подтверждение пользователю
        await update.message.reply_text(
            f"✅ <b>Финальный проект успешно отправлен!</b>\n\n"
            f"Команда: <b>{team_name}</b>\n"
            f"Ссылка: {url}\n\n"
            f"Администраторы получат уведомление о вашей работе.",
            parse_mode='HTML'
        )

        # Отправляем уведомление всем администраторам
        user = update.effective_user
        username = f"@{user.username}" if user.username else "нет username"
        participant = await queries.get_participant_by_telegram_id(db_path, user.id)
        full_name = f"{participant['first_name']} {participant['last_name']}" if participant else "Неизвестный пользователь"

        admin_message = (
            f"🎯 <b>НОВЫЙ ФИНАЛЬНЫЙ ПРОЕКТ!</b>\n\n"
            f"Команда: <b>{team_name}</b>\n"
            f"Отправил: {full_name} ({username})\n"
            f"Telegram ID: <code>{user.id}</code>\n\n"
            f"Ссылка на проект:\n{url}"
        )

        # Отправляем уведомление каждому админу
        for admin_id in admin_ids:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=admin_message,
                    parse_mode='HTML'
                )
                logger.info(f"[FINAL_SUBMISSION] Уведомление отправлено админу ID:{admin_id}")
            except Exception as e:
                logger.error(f"[FINAL_SUBMISSION] Не удалось отправить уведомление админу ID:{admin_id}: {e}")

        # Очищаем данные пользователя
        context.user_data.clear()

        return ConversationHandler.END

    except Exception as e:
        logger.error(f"[FINAL_SUBMISSION] Ошибка при сохранении финального проекта: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ Произошла ошибка при сохранении вашего проекта. Пожалуйста, попробуйте позже."
        )
        return ConversationHandler.END




async def view_all_final_submissions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает все финальные проекты (только для админов).
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])
    db_path = context.bot_data.get('db_path')

    logger.info(f"[FINAL_SUBMISSIONS] Запрос всех финальных проектов: {get_user_info(update)}")

    # Проверка прав доступа
    if user_id not in admin_ids:
        logger.warning(f"[FINAL_SUBMISSIONS] Отказ в доступе (не в списке админов): {get_user_info(update)}")
        await update.message.reply_text(
            "У вас нет доступа к этой команде."
        )
        return

    # Получаем все финальные проекты
    submissions = await queries.get_all_final_submissions(db_path)

    if not submissions:
        await update.message.reply_text(
            "📭 <b>Финальные проекты</b>\n\n"
            "Пока не отправлено ни одного финального проекта.",
            parse_mode='HTML'
        )
        return

    # Формируем сообщение со списком всех проектов
    message = f"🎯 <b>Все финальные проекты ({len(submissions)})</b>\n\n"

    for i, sub in enumerate(submissions, 1):
        username = f"@{sub['telegram_id']}" if sub.get('telegram_id') else "нет username"
        message += (
            f"{i}. <b>{sub['team_name']}</b> (код: {sub['team_code']})\n"
            f"   Отправил: {sub['first_name']} {sub['last_name']} ({username})\n"
            f"   Ссылка: {sub['submission_url']}\n"
            f"   Дата: {sub['submitted_at']}\n\n"
        )

    # Telegram имеет лимит на длину сообщения (4096 символов)
    if len(message) > 4000:
        # Разбиваем на несколько сообщений
        messages = []
        current_message = f"🎯 <b>Все финальные проекты ({len(submissions)})</b>\n\n"

        for i, sub in enumerate(submissions, 1):
            username = f"@{sub['telegram_id']}" if sub.get('telegram_id') else "нет username"
            entry = (
                f"{i}. <b>{sub['team_name']}</b> (код: {sub['team_code']})\n"
                f"   Отправил: {sub['first_name']} {sub['last_name']} ({username})\n"
                f"   Ссылка: {sub['submission_url']}\n"
                f"   Дата: {sub['submitted_at']}\n\n"
            )

            if len(current_message) + len(entry) > 4000:
                messages.append(current_message)
                current_message = entry
            else:
                current_message += entry

        if current_message:
            messages.append(current_message)

        for msg in messages:
            await update.message.reply_text(msg, parse_mode='HTML')
    else:
        await update.message.reply_text(message, parse_mode='HTML')

    logger.info(f"[FINAL_SUBMISSIONS] Отправлен список из {len(submissions)} финальных проектов")


def create_final_submission_conversation_handler() -> ConversationHandler:
    """
    Создаёт ConversationHandler для отправки финального проекта.

    Returns:
        ConversationHandler: Настроенный обработчик разговора
    """
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(start_final_submission, pattern='^submit_final_project$')],
        states={
            FINAL_PROJECT_URL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_final_url)
            ],
        },
        fallbacks=[],
        per_user=True,
        per_chat=True
    )
