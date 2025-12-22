import logging
from logging.handlers import RotatingFileHandler
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from utils.config import load_config
from database.models import initialize_database
from handlers.registration import create_conversation_handler
from handlers.admin import (
    admin_command,
    create_broadcast_conversation_handler,
    toggle_registration,
    registration_status
)
from handlers.common import help_command
from handlers.tasks import (
    create_task_conversation_handler,
    create_submit_task_conversation_handler,
    list_tasks,
    list_all_tasks_admin,
    view_task_submissions,
    view_task_callback,
    back_to_tasks_callback
)
from handlers.final_submission import (
    create_final_submission_conversation_handler,
    view_all_final_submissions,
    show_final_menu
)


def setup_logging(log_file_path: str):
    """
    Настройка логирования с выводом в консоль и файл.

    Args:
        log_file_path: Путь к файлу для сохранения логов
    """
    # Создаем директорию для логов если её нет
    log_dir = os.path.dirname(log_file_path)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # Формат логов
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

    # Настройка корневого логгера
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # Очистка существующих обработчиков
    root_logger.handlers.clear()

    # Обработчик для консоли
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(log_format))
    root_logger.addHandler(console_handler)

    # Обработчик для файла с ротацией (максимум 10 МБ, 5 резервных копий)
    file_handler = RotatingFileHandler(
        log_file_path,
        maxBytes=10 * 1024 * 1024,  # 10 МБ
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(log_format))
    root_logger.addHandler(file_handler)


logger = logging.getLogger(__name__)


async def post_init(application: Application):
    """
    Инициализация после создания приложения.
    Создаёт таблицы БД и сохраняет конфигурацию в bot_data.
    """
    config = application.bot_data.get('config')
    db_path = config['DATABASE_PATH']

    logger.info(f"Инициализация базы данных: {db_path}")
    await initialize_database(db_path)
    logger.info("База данных инициализирована")


async def error_handler(update: Update, context):
    """
    Обработчик ошибок.
    """
    # Получаем информацию о пользователе если есть
    user_info = "Unknown user"
    if update and update.effective_user:
        user = update.effective_user
        username = f"@{user.username}" if user.username else "no_username"
        user_info = f"ID:{user.id} ({username})"

    logger.error(
        f"[ERROR] Ошибка для пользователя {user_info}: {context.error}",
        exc_info=context.error
    )

    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Произошла ошибка при обработке вашего запроса. "
                "Пожалуйста, попробуйте снова или используйте /cancel для отмены."
            )
        except Exception as e:
            logger.error(f"[ERROR] Не удалось отправить сообщение об ошибке: {e}")


def main():
    """
    Главная функция - запуск бота.
    """
    try:
        # Загрузка конфигурации
        config = load_config()

        # Настройка логирования
        setup_logging(config['LOG_FILE_PATH'])
        logger.info("Логирование настроено")
        logger.info(f"Логи сохраняются в файл: {config['LOG_FILE_PATH']}")
        logger.info("Загрузка конфигурации...")
        logger.info(f"Конфигурация загружена. Администраторов: {len(config['ADMIN_IDS'])}")

        if config['FINAL_SUBMISSION_DEADLINE']:
            logger.info(f"Дедлайн отправки итоговых проектов: {config['FINAL_SUBMISSION_DEADLINE'].strftime('%Y-%m-%d %H:%M')}")
        else:
            logger.info("Дедлайн отправки итоговых проектов не установлен")

        # Создание приложения
        application = Application.builder().token(config['BOT_TOKEN']).post_init(post_init).build()

        # Сохранение конфигурации в bot_data для доступа из обработчиков
        application.bot_data['config'] = config
        application.bot_data['db_path'] = config['DATABASE_PATH']
        application.bot_data['admin_ids'] = config['ADMIN_IDS']
        application.bot_data['final_deadline'] = config['FINAL_SUBMISSION_DEADLINE']

        # Регистрация ConversationHandler для регистрации
        conv_handler = create_conversation_handler(config['DATABASE_PATH'])
        application.add_handler(conv_handler)

        # Регистрация ConversationHandler для рассылки
        broadcast_handler = create_broadcast_conversation_handler()
        application.add_handler(broadcast_handler)

        # Регистрация ConversationHandler для создания заданий (админы)
        create_task_handler = create_task_conversation_handler()
        application.add_handler(create_task_handler)

        # Регистрация ConversationHandler для отправки решений (участники)
        submit_task_handler = create_submit_task_conversation_handler()
        application.add_handler(submit_task_handler)

        # Регистрация ConversationHandler для отправки финального проекта
        final_submission_handler = create_final_submission_conversation_handler()
        application.add_handler(final_submission_handler)

        # Регистрация команды /admin
        application.add_handler(CommandHandler('admin', admin_command))

        # Регистрация команд управления регистрацией
        application.add_handler(CommandHandler('toggle_registration', toggle_registration))
        application.add_handler(CommandHandler('registration_status', registration_status))

        # Регистрация команд для заданий
        application.add_handler(CommandHandler('tasks', list_tasks))
        application.add_handler(CommandHandler('list_tasks_admin', list_all_tasks_admin))
        application.add_handler(CommandHandler('task_submissions', view_task_submissions))

        # Регистрация команды для отправки финального проекта (участники)
        application.add_handler(CommandHandler('final', show_final_menu))

        # Регистрация команды для просмотра финальных проектов (админы)
        application.add_handler(CommandHandler('final_projects', view_all_final_submissions))

        # Регистрация callback handlers для заданий
        application.add_handler(CallbackQueryHandler(view_task_callback, pattern=r'^view_task_\d+$'))
        application.add_handler(CallbackQueryHandler(back_to_tasks_callback, pattern=r'^back_to_tasks$'))

        # Регистрация команды /help
        application.add_handler(CommandHandler('help', help_command))

        # Регистрация обработчика ошибок
        application.add_error_handler(error_handler)

        logger.info("Бот запущен. Нажмите Ctrl+C для остановки.")

        # Запуск бота
        application.run_polling(allowed_updates=Update.ALL_TYPES)

    except ValueError as e:
        logger.error(f"Ошибка конфигурации: {e}")
        logger.error("Убедитесь, что .env файл создан и содержит все необходимые параметры.")
        logger.error("См. .env.example для примера.")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)


if __name__ == "__main__":
    main()
