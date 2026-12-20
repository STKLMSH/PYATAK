# Интерактивный развлекательный игровой бот для Discord 

## Структура проекта

```
PYATAK/
├── .github/
│   └── workflows/
│       └── pyatak.yml        # CI/CD через GitHub Actions
│
├── bot/                      # Основной код бота
│   ├── __init__.py           
│   ├── __main__.py           # Точка входа и настройка приложения
│   ├── bot.py                # Команды и взаимодействие с Discord
│   ├── game.py               # Игровая логика и проверка слов
│   ├── render.py             # Отрисовка игрового поля
│   ├── service.py            # Управление игровыми сессиями
│   ├── sharing.py            # Публикация результатов партии игрока
│   ├── stats.py              # Расчёт игровой статистики пользователей
│   ├── storage.py            # Работа с БД SQLite
│   └── words.py              # Загрузка и обработка словарей
│
├── data/                     # Игровые данные
│   ├── allowed.txt           # Список допустимых слов
│   └── answers.txt           # Список загадываемых слов
│
├── deploy/                   # Развёртывание на сервере
│   ├── compose.yaml          # Конфигурация Docker для сервера
│   └── update.sh             # Обновление и откат версии бота
│
├── state/                    # Создаётся при запуске
│   └── games.sqlite3         # БД
│
├── tests/                    # Автоматические тесты
│   ├── __init__.py
│   ├── test_game.py          # Проверка игровой логики
│   ├── test_messages.py      # Проверка игровых сообщений
│   ├── test_service.py       # Проверка игровых сессий
│   ├── test_stats.py         # Проверка расчёта статистики
│   └── test_threads.py       # Проверка веток и взаимодействия с Discord
│
├── .dockerignore             
├── .env                      
├── .env.example              
├── .gitignore                
├── build_words.py            # Генерация словаря
├── compose.yaml              
├── Dockerfile                
├── requirements.txt          # Зависимости проекта
└── start.bat                 # Запуск бота в Windows
```