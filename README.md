# Legal Telegram Bot

Production-ready MVP Telegram-бота для юридической компании на `Python + aiogram 3 + SQLAlchemy 2 + PostgreSQL`.

## Возможности
- регистрация клиента
- создание заявок по юридическим категориям
- загрузка документов
- получение реквизитов
- отправка чека
- просмотр статусов
- админ-панель сотрудников
- назначение ответственного
- подтверждение оплаты
- логирование действий

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate  # Linux / macOS
# .venv\Scripts\activate  # Windows

pip install -r requirements.txt
cp .env.example .env
python -m app.main
```

Бот при первом запуске создаст таблицы автоматически.  
Alembic включен в зависимости для дальнейших миграций, но для MVP ручная инициализация не требуется.
