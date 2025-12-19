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
from utils.validators import validate_full_name, validate_team_name, validate_team_code
from utils.team_code import generate_unique_team_code, normalize_team_code

logger = logging.getLogger(__name__)

# Определение состояний разговора
FULLNAME, ROLE_CHOICE, TEAM_NAME, TEAM_CODE = range(4)

# Константа - максимальное количество участников в команде
MAX_TEAM_SIZE = 3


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


async def start_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Точка входа - начало регистрации.
    Проверяет, зарегистрирован ли пользователь, и запрашивает имя.
    """
    user_id = update.effective_user.id
    db_path = context.bot_data.get('db_path')

    logger.info(f"[START] Пользователь начал регистрацию: {get_user_info(update)}")

    # Проверка, включена ли регистрация
    is_registration_enabled = await queries.is_registration_enabled(db_path)
    if not is_registration_enabled:
        logger.info(f"[START] Регистрация закрыта для пользователя: {get_user_info(update)}")
        await update.message.reply_text(
            "🔒 <b>Регистрация закрыта</b>\n\n"
            "В данный момент регистрация на хакатон закрыта.\n"
            "Пожалуйста, следите за объявлениями.",
            parse_mode='HTML'
        )
        return ConversationHandler.END

    # Проверка существующей регистрации
    existing = await queries.get_participant_by_telegram_id(db_path, user_id)
    if existing:
        logger.info(f"[START] Пользователь уже зарегистрирован: {get_user_info(update)}")
        team_info = ""
        if existing['team_id']:
            team = await queries.get_team_by_id(db_path, existing['team_id'])
            if team:
                role = "лидер" if existing['is_leader'] else "участник"
                team_info = f"\nВы {role} команды '{team['name']}' (код: {team['code']})"

        await update.message.reply_text(
            f"Вы уже зарегистрированы как {existing['first_name']} {existing['last_name']}.{team_info}\n\n"
            f"Используйте /cancel для выхода."
        )
        return ConversationHandler.END

    # Очистка данных пользователя
    context.user_data.clear()

    logger.info(f"[START] Пользователь начинает новую регистрацию: {get_user_info(update)}")

    await update.message.reply_text(
        "Добро пожаловать на регистрацию хакатона!\n\n"
        "Введите ваше имя и фамилию через пробел (например: Иван Иванов):"
    )
    return FULLNAME


async def handle_fullname(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает состояние FULLNAME - получает имя и фамилию, показывает выбор роли.
    """
    full_name_input = update.message.text.strip()

    logger.info(f"[FULLNAME] {get_user_info(update)} ввёл имя и фамилию: '{full_name_input}'")

    # Валидация полного имени
    is_valid, first_name, last_name = validate_full_name(full_name_input)
    if not is_valid:
        # В случае ошибки first_name содержит сообщение об ошибке
        error_msg = first_name
        logger.warning(f"[FULLNAME] {get_user_info(update)} ввёл невалидные данные: '{full_name_input}' - {error_msg}")
        await update.message.reply_text(
            f"Ошибка: {error_msg}\n\n"
            f"Пожалуйста, введите корректные имя и фамилию через пробел (например: Иван Иванов):"
        )
        return FULLNAME

    # Сохранение имени и фамилии
    context.user_data['first_name'] = first_name
    context.user_data['last_name'] = last_name

    logger.info(f"[FULLNAME] {get_user_info(update)} успешно ввёл: {first_name} {last_name}")

    # Показываем inline клавиатуру для выбора роли
    keyboard = [
        [InlineKeyboardButton("Командир команды", callback_data='leader')],
        [InlineKeyboardButton("Участник команды", callback_data='member')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"Спасибо, {first_name} {last_name}!\n\n"
        f"Выберите вашу роль:",
        reply_markup=reply_markup
    )
    return ROLE_CHOICE


async def handle_role_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает состояние ROLE_CHOICE - получает выбор роли через callback.
    """
    query = update.callback_query
    await query.answer()

    choice = query.data

    logger.info(f"[ROLE_CHOICE] {get_user_info(update)} выбрал роль: '{choice}'")

    if choice == 'leader':
        context.user_data['is_leader'] = True
        await query.edit_message_text(
            "Вы выбрали роль: Командир команды\n\n"
            "Введите название вашей команды:"
        )
        return TEAM_NAME
    elif choice == 'member':
        context.user_data['is_leader'] = False
        await query.edit_message_text(
            "Вы выбрали роль: Участник команды\n\n"
            "Введите код команды, который вам дал командир:"
        )
        return TEAM_CODE

    return ROLE_CHOICE


async def handle_team_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает состояние TEAM_NAME - создаёт команду и регистрирует лидера.
    """
    team_name = update.message.text.strip()
    db_path = context.bot_data.get('db_path')

    logger.info(f"[TEAM_NAME] {get_user_info(update)} ввёл название команды: '{team_name}'")

    # Валидация названия команды
    is_valid, error_msg = validate_team_name(team_name)
    if not is_valid:
        logger.warning(f"[TEAM_NAME] {get_user_info(update)} ввёл невалидное название: '{team_name}' - {error_msg}")
        await update.message.reply_text(
            f"Ошибка: {error_msg}\n\nПожалуйста, введите корректное название команды:"
        )
        return TEAM_NAME

    # Проверка уникальности названия команды
    existing_team = await queries.get_team_by_name(db_path, team_name)
    if existing_team:
        logger.warning(
            f"[TEAM_NAME] {get_user_info(update)} пытается создать команду с существующим названием: '{team_name}'"
        )
        await update.message.reply_text(
            f"Команда с названием '{team_name}' уже существует.\n\n"
            f"Пожалуйста, выберите другое название:"
        )
        return TEAM_NAME

    try:
        # Генерация уникального кода команды
        team_code = await generate_unique_team_code(
            queries.get_team_by_code,
            db_path,
            length=6
        )

        user_id = update.effective_user.id

        # Создание команды
        team_id = await queries.create_team(
            db_path,
            name=team_name,
            code=team_code,
            leader_id=user_id
        )

        logger.info(
            f"[TEAM_NAME] Создана команда: ID={team_id}, название='{team_name}', "
            f"код='{team_code}', лидер={get_user_info(update)}"
        )

        # Создание участника (лидера)
        await queries.create_participant(
            db_path,
            telegram_id=user_id,
            first_name=context.user_data['first_name'],
            last_name=context.user_data['last_name'],
            team_id=team_id,
            is_leader=1
        )

        logger.info(
            f"[TEAM_NAME] Лидер зарегистрирован: {get_user_info(update)} - "
            f"{context.user_data['first_name']} {context.user_data['last_name']}"
        )

        await update.message.reply_text(
            f"Отлично! Команда '{team_name}' создана.\n\n"
            f"Ваш код команды: {team_code}\n\n"
            f"Передайте этот код участникам вашей команды для регистрации.\n\n"
            f"Регистрация завершена!"
        )

        # Очистка данных
        context.user_data.clear()
        return ConversationHandler.END

    except Exception as e:
        logger.error(f"[TEAM_NAME] Ошибка при создании команды для {get_user_info(update)}: {e}", exc_info=True)
        await update.message.reply_text(
            "Произошла ошибка при создании команды. Попробуйте снова или используйте /cancel для отмены."
        )
        return TEAM_NAME


async def handle_team_code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обрабатывает состояние TEAM_CODE - проверяет код и добавляет участника в команду.
    """
    code_input = update.message.text.strip()
    db_path = context.bot_data.get('db_path')

    logger.info(f"[TEAM_CODE] {get_user_info(update)} ввёл код команды: '{code_input}'")

    # Валидация формата кода
    is_valid, error_msg = validate_team_code(code_input)
    if not is_valid:
        logger.warning(f"[TEAM_CODE] {get_user_info(update)} ввёл невалидный код: '{code_input}' - {error_msg}")
        await update.message.reply_text(
            f"Ошибка: {error_msg}\n\nПожалуйста, введите корректный код команды:"
        )
        return TEAM_CODE

    # Нормализация кода
    code = normalize_team_code(code_input)

    # Проверка существования команды
    team = await queries.get_team_by_code(db_path, code)
    if not team:
        logger.warning(f"[TEAM_CODE] {get_user_info(update)} ввёл несуществующий код: '{code}'")
        await update.message.reply_text(
            f"Команда с кодом '{code}' не найдена.\n\n"
            f"Проверьте правильность кода и попробуйте снова, или используйте /cancel для отмены."
        )
        return TEAM_CODE

    # Проверка лимита участников команды
    member_count = await queries.get_team_member_count(db_path, team['id'])
    if member_count >= MAX_TEAM_SIZE:
        logger.warning(
            f"[TEAM_CODE] {get_user_info(update)} пытается присоединиться к переполненной команде '{team['name']}' "
            f"({member_count}/{MAX_TEAM_SIZE})"
        )
        await update.message.reply_text(
            f"Команда '{team['name']}' уже заполнена (максимум {MAX_TEAM_SIZE} участников).\n\n"
            f"Попросите командира создать новую команду или введите другой код команды.\n"
            f"Используйте /cancel для отмены."
        )
        return TEAM_CODE

    try:
        user_id = update.effective_user.id

        # Создание участника
        await queries.create_participant(
            db_path,
            telegram_id=user_id,
            first_name=context.user_data['first_name'],
            last_name=context.user_data['last_name'],
            team_id=team['id'],
            is_leader=0
        )

        logger.info(
            f"[TEAM_CODE] Участник присоединился к команде '{team['name']}': "
            f"{get_user_info(update)} - {context.user_data['first_name']} {context.user_data['last_name']}"
        )

        await update.message.reply_text(
            f"Отлично! Вы присоединились к команде '{team['name']}'.\n\n"
            f"Регистрация завершена!"
        )

        # Очистка данных
        context.user_data.clear()
        return ConversationHandler.END

    except Exception as e:
        logger.error(f"[TEAM_CODE] Ошибка при добавлении участника {get_user_info(update)}: {e}", exc_info=True)
        await update.message.reply_text(
            "Произошла ошибка при регистрации. Возможно, вы уже зарегистрированы. "
            "Используйте /cancel для отмены."
        )
        return TEAM_CODE


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обработчик отмены - выход из регистрации.
    """
    logger.info(f"[CANCEL] {get_user_info(update)} отменил регистрацию")

    context.user_data.clear()
    await update.message.reply_text(
        "Регистрация отменена. Используйте /start для начала новой регистрации."
    )
    return ConversationHandler.END


def create_conversation_handler(db_path: str) -> ConversationHandler:
    """
    Создаёт и возвращает ConversationHandler для регистрации.

    Args:
        db_path: Путь к базе данных

    Returns:
        ConversationHandler: Настроенный обработчик разговора
    """
    return ConversationHandler(
        entry_points=[CommandHandler('start', start_registration)],
        states={
            FULLNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_fullname)],
            ROLE_CHOICE: [CallbackQueryHandler(handle_role_choice)],
            TEAM_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_team_name)],
            TEAM_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_team_code)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="registration_conversation",
        persistent=False
    )
