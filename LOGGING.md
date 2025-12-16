# Логирование в боте регистрации

## Формат логов

Все логи содержат информацию о пользователе в формате:
```
ID:123456789 (@username) Имя Фамилия
```

Если у пользователя нет username, отображается `no_username`.

## Категории логов

### [START] - Начало регистрации
```
[START] Пользователь начал регистрацию: ID:123456 (@john_doe) John Doe
[START] Пользователь уже зарегистрирован: ID:123456 (@john_doe) John Doe
[START] Пользователь начинает новую регистрацию: ID:123456 (@john_doe) John Doe
```

### [NAME] - Ввод имени
```
[NAME] ID:123456 (@john_doe) John Doe ввёл имя: 'Иван'
[NAME] ID:123456 (@john_doe) John Doe ввёл невалидное имя: 'A' - Имя должно содержать минимум 2 символа
```

### [SURNAME] - Ввод фамилии
```
[SURNAME] ID:123456 (@john_doe) John Doe ввёл фамилию: 'Иванов'
[SURNAME] ID:123456 (@john_doe) John Doe ввёл невалидную фамилию: '123' - Имя может содержать только буквы, пробелы, дефисы и апострофы
```

### [ROLE_CHOICE] - Выбор роли
```
[ROLE_CHOICE] ID:123456 (@john_doe) John Doe выбрал роль: 'leader'
[ROLE_CHOICE] ID:123456 (@john_doe) John Doe выбрал роль: 'member'
```

### [TEAM_NAME] - Создание команды (лидер)
```
[TEAM_NAME] ID:123456 (@john_doe) John Doe ввёл название команды: 'Команда Победителей'
[TEAM_NAME] Создана команда: ID=1, название='Команда Победителей', код='A3KT7B', лидер=ID:123456 (@john_doe) John Doe
[TEAM_NAME] Лидер зарегистрирован: ID:123456 (@john_doe) John Doe - Иван Иванов
[TEAM_NAME] Ошибка при создании команды для ID:123456 (@john_doe) John Doe: ...
```

### [TEAM_CODE] - Присоединение к команде (участник)
```
[TEAM_CODE] ID:789012 (@jane_smith) Jane Smith ввёл код команды: 'a3kt7b'
[TEAM_CODE] ID:789012 (@jane_smith) Jane Smith ввёл невалидный код: '12' - Код команды должен содержать от 4 до 10 символов
[TEAM_CODE] ID:789012 (@jane_smith) Jane Smith ввёл несуществующий код: 'WRONG1'
[TEAM_CODE] Участник присоединился к команде 'Команда Победителей': ID:789012 (@jane_smith) Jane Smith - Пётр Петров
[TEAM_CODE] Ошибка при добавлении участника ID:789012 (@jane_smith) Jane Smith: ...
```

### [CANCEL] - Отмена регистрации
```
[CANCEL] ID:123456 (@john_doe) John Doe отменил регистрацию
```

### [ADMIN] - Админ-команды
```
[ADMIN] Попытка доступа к админ-панели: ID:123456 (@admin_user) Admin User
[ADMIN] Отказ в доступе (не в списке админов): ID:999999 (@hacker) Hacker Name
[ADMIN] Доступ разрешён: ID:123456 (@admin_user) Admin User
[ADMIN] Статистика: команд=5, участников=20 запрошено пользователем ID:123456 (@admin_user) Admin User
[ADMIN] Нет регистраций для отображения
[ADMIN] Отправка 2 сообщений(я) с данными регистраций
[ADMIN] Отправлено сообщение 1/2
```

### [HELP] - Запрос справки
```
[HELP] Запрос справки от: ID:123456 (@john_doe) John Doe
```

### [ERROR] - Ошибки
```
[ERROR] Ошибка для пользователя ID:123456 (@john_doe): division by zero
[ERROR] Не удалось отправить сообщение об ошибке: ...
```

## Просмотр логов в режиме реального времени

При запуске бота логи выводятся в консоль. Для просмотра в реальном времени:

```bash
uv run python main.py
```

## Пример вывода логов

```
2025-12-15 14:23:45 - handlers.registration - INFO - [START] Пользователь начал регистрацию: ID:123456789 (@john_doe) John Doe
2025-12-15 14:23:48 - handlers.registration - INFO - [NAME] ID:123456789 (@john_doe) John Doe ввёл имя: 'Иван'
2025-12-15 14:23:52 - handlers.registration - INFO - [SURNAME] ID:123456789 (@john_doe) John Doe ввёл фамилию: 'Иванов'
2025-12-15 14:23:55 - handlers.registration - INFO - [ROLE_CHOICE] ID:123456789 (@john_doe) John Doe выбрал роль: 'leader'
2025-12-15 14:24:02 - handlers.registration - INFO - [TEAM_NAME] ID:123456789 (@john_doe) John Doe ввёл название команды: 'Победители'
2025-12-15 14:24:02 - handlers.registration - INFO - [TEAM_NAME] Создана команда: ID=1, название='Победители', код='A3KT7B', лидер=ID:123456789 (@john_doe) John Doe
2025-12-15 14:24:02 - handlers.registration - INFO - [TEAM_NAME] Лидер зарегистрирован: ID:123456789 (@john_doe) John Doe - Иван Иванов
```

## Мониторинг активности

Для отслеживания активности пользователей можно фильтровать логи по ID:

```bash
# При сохранении логов в файл
uv run python main.py > bot.log 2>&1

# Просмотр активности конкретного пользователя
grep "ID:123456789" bot.log

# Просмотр всех регистраций
grep "зарегистрирован" bot.log

# Просмотр ошибок
grep "ERROR" bot.log
```
