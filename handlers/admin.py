from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    filters
)
from typing import List
import logging
import asyncio

from database import queries

logger = logging.getLogger(__name__)

# Состояние для ConversationHandler рассылки
BROADCAST_MESSAGE = 0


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


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /admin - показывает все регистрации.
    Доступна только администраторам из ADMIN_IDS.
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    logger.info(f"[ADMIN] Попытка доступа к админ-панели: {get_user_info(update)}")

    # Проверка прав доступа
    if user_id not in admin_ids:
        logger.warning(f"[ADMIN] Отказ в доступе (не в списке админов): {get_user_info(update)}")
        await update.message.reply_text(
            "У вас нет доступа к этой команде."
        )
        return

    logger.info(f"[ADMIN] Доступ разрешён: {get_user_info(update)}")

    db_path = context.bot_data.get('db_path')

    # Получение статистики
    stats = await queries.get_stats(db_path)

    logger.info(
        f"[ADMIN] Статистика: команд={stats['teams']}, участников={stats['participants']} "
        f"запрошено пользователем {get_user_info(update)}"
    )

    # Получение всех регистраций
    registrations = await queries.get_all_registrations(db_path)

    if not registrations:
        logger.info(f"[ADMIN] Нет регистраций для отображения")
        await update.message.reply_text(
            "Пока нет зарегистрированных участников."
        )
        return

    # Форматирование данных
    messages = format_registrations(registrations, stats)

    logger.info(f"[ADMIN] Отправка {len(messages)} сообщений(я) с данными регистраций")

    # Отправка сообщений (с учётом лимита Telegram в 4096 символов)
    for i, message in enumerate(messages, 1):
        await update.message.reply_text(message, parse_mode='HTML')
        logger.debug(f"[ADMIN] Отправлено сообщение {i}/{len(messages)}")


def format_registrations(registrations: List[dict], stats: dict) -> List[str]:
    """
    Форматирует данные регистраций в текстовый вид.

    Args:
        registrations: Список команд с участниками
        stats: Статистика (количество команд и участников)

    Returns:
        List[str]: Список сообщений (разбитых по лимиту символов)
    """
    MAX_MESSAGE_LENGTH = 4000  # Запас для безопасности

    # Заголовок
    header = (
        f"<b>📊 Статистика регистраций</b>\n\n"
        f"Всего команд: {stats['teams']}\n"
        f"Всего участников: {stats['participants']}\n"
        f"{'=' * 30}\n\n"
    )

    parts = [header]
    current_message = header

    for team_data in registrations:
        # Форматирование команды
        if team_data['team_id'] is None:
            # Участники без команды
            team_section = f"<b>❌ {team_data['team_name']}</b>\n"
        else:
            team_section = (
                f"<b>📌 {team_data['team_name']}</b> "
                f"(Код: <code>{team_data['team_code']}</code>)\n"
            )

        # Добавление участников
        for participant in team_data['participants']:
            if participant['is_leader']:
                team_section += f"  👑 <b>{participant['name']}</b> (ID: {participant['telegram_id']})\n"
            else:
                team_section += f"  👤 {participant['name']} (ID: {participant['telegram_id']})\n"

        team_section += "\n"

        # Проверка длины сообщения
        if len(current_message) + len(team_section) > MAX_MESSAGE_LENGTH:
            # Текущее сообщение полное, начинаем новое
            parts.append(current_message)
            current_message = team_section
        else:
            current_message += team_section

    # Добавление последнего сообщения
    if current_message and current_message != header:
        parts.append(current_message)

    # Если есть только заголовок, возвращаем его
    if len(parts) == 1:
        return parts

    # Если несколько сообщений, добавляем нумерацию
    if len(parts) > 1:
        numbered_parts = []
        for i, part in enumerate(parts, 1):
            if i == 1:
                numbered_parts.append(f"{part}(Часть {i}/{len(parts)})")
            else:
                numbered_parts.append(f"(Часть {i}/{len(parts)})\n\n{part}")
        return numbered_parts

    return parts


async def start_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Начало процесса рассылки. Проверяет права админа.
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    logger.info(f"[BROADCAST] Попытка начать рассылку: {get_user_info(update)}")

    # Проверка прав доступа
    if user_id not in admin_ids:
        logger.warning(f"[BROADCAST] Отказ в доступе (не в списке админов): {get_user_info(update)}")
        await update.message.reply_text(
            "У вас нет доступа к этой команде."
        )
        return ConversationHandler.END

    logger.info(f"[BROADCAST] Доступ разрешён: {get_user_info(update)}")

    db_path = context.bot_data.get('db_path')
    stats = await queries.get_stats(db_path)

    if stats['participants'] == 0:
        logger.info(f"[BROADCAST] Нет зарегистрированных участников для рассылки")
        await update.message.reply_text(
            "Нет зарегистрированных участников для рассылки."
        )
        return ConversationHandler.END

    await update.message.reply_text(
        f"📢 <b>Рассылка сообщения</b>\n\n"
        f"Количество получателей: {stats['participants']}\n\n"
        f"Введите сообщение для рассылки или используйте /cancel_broadcast для отмены:",
        parse_mode='HTML'
    )

    return BROADCAST_MESSAGE


async def handle_broadcast_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Получает сообщение и выполняет рассылку всем зарегистрированным пользователям.
    """
    message_text = update.message.text.strip()
    db_path = context.bot_data.get('db_path')

    logger.info(f"[BROADCAST] Получено сообщение для рассылки от {get_user_info(update)}: '{message_text[:50]}...'")

    if not message_text:
        await update.message.reply_text(
            "Сообщение не может быть пустым. Введите сообщение или используйте /cancel_broadcast:"
        )
        return BROADCAST_MESSAGE

    # Получаем все telegram_id
    telegram_ids = await queries.get_all_telegram_ids(db_path)

    if not telegram_ids:
        logger.warning(f"[BROADCAST] Нет получателей для рассылки")
        await update.message.reply_text(
            "Нет зарегистрированных участников для рассылки."
        )
        return ConversationHandler.END

    await update.message.reply_text(
        f"⏳ Начинаю рассылку для {len(telegram_ids)} получателей..."
    )

    # Рассылка сообщений
    success_count = 0
    failed_count = 0
    failed_ids = []

    for telegram_id in telegram_ids:
        try:
            await context.bot.send_message(
                chat_id=telegram_id,
                text=message_text
            )
            success_count += 1
            logger.debug(f"[BROADCAST] Сообщение отправлено пользователю {telegram_id}")

            # Небольшая задержка чтобы не превысить лимиты Telegram API
            await asyncio.sleep(0.05)

        except Exception as e:
            failed_count += 1
            failed_ids.append(telegram_id)
            logger.error(f"[BROADCAST] Ошибка отправки пользователю {telegram_id}: {e}")

    # Отчёт о рассылке
    report = (
        f"✅ <b>Рассылка завершена</b>\n\n"
        f"Успешно отправлено: {success_count}\n"
        f"Ошибок: {failed_count}\n"
    )

    if failed_ids:
        report += f"\nНе удалось отправить пользователям:\n"
        for failed_id in failed_ids[:10]:  # Показываем первые 10
            report += f"• {failed_id}\n"
        if len(failed_ids) > 10:
            report += f"... и ещё {len(failed_ids) - 10}"

    logger.info(
        f"[BROADCAST] Рассылка завершена {get_user_info(update)}: "
        f"успешно={success_count}, ошибок={failed_count}"
    )

    await update.message.reply_text(report, parse_mode='HTML')

    return ConversationHandler.END


async def cancel_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Отмена процесса рассылки.
    """
    logger.info(f"[BROADCAST] Рассылка отменена: {get_user_info(update)}")

    await update.message.reply_text(
        "Рассылка отменена."
    )
    return ConversationHandler.END


async def toggle_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Переключает состояние регистрации (включено/выключено).
    Доступна только администраторам.
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    logger.info(f"[TOGGLE_REG] Попытка переключить регистрацию: {get_user_info(update)}")

    # Проверка прав доступа
    if user_id not in admin_ids:
        logger.warning(f"[TOGGLE_REG] Отказ в доступе (не в списке админов): {get_user_info(update)}")
        await update.message.reply_text(
            "У вас нет доступа к этой команде."
        )
        return

    logger.info(f"[TOGGLE_REG] Доступ разрешён: {get_user_info(update)}")

    db_path = context.bot_data.get('db_path')

    # Получаем текущее состояние
    is_enabled = await queries.is_registration_enabled(db_path)

    # Переключаем состояние
    new_state = '0' if is_enabled else '1'
    await queries.set_setting(db_path, 'registration_enabled', new_state)

    status_text = "включена" if new_state == '1' else "выключена"
    icon = "✅" if new_state == '1' else "🔒"

    logger.info(f"[TOGGLE_REG] Регистрация {status_text} пользователем {get_user_info(update)}")

    await update.message.reply_text(
        f"{icon} <b>Регистрация {status_text}</b>\n\n"
        f"Текущий статус: {'пользователи могут регистрироваться' if new_state == '1' else 'регистрация закрыта'}",
        parse_mode='HTML'
    )


async def registration_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает текущий статус регистрации.
    Доступна только администраторам.
    """
    user_id = update.effective_user.id
    admin_ids = context.bot_data.get('admin_ids', [])

    if user_id not in admin_ids:
        await update.message.reply_text("У вас нет доступа к этой команде.")
        return

    db_path = context.bot_data.get('db_path')
    is_enabled = await queries.is_registration_enabled(db_path)

    status_text = "включена" if is_enabled else "выключена"
    icon = "✅" if is_enabled else "🔒"

    await update.message.reply_text(
        f"{icon} <b>Статус регистрации:</b> {status_text}\n\n"
        f"Используйте /toggle_registration для изменения.",
        parse_mode='HTML'
    )


def create_broadcast_conversation_handler() -> ConversationHandler:
    """
    Создаёт и возвращает ConversationHandler для рассылки.

    Returns:
        ConversationHandler: Настроенный обработчик разговора для рассылки
    """
    return ConversationHandler(
        entry_points=[CommandHandler('broadcast', start_broadcast)],
        states={
            BROADCAST_MESSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_broadcast_message)
            ],
        },
        fallbacks=[CommandHandler('cancel_broadcast', cancel_broadcast)],
        name="broadcast_conversation",
        persistent=False
    )
