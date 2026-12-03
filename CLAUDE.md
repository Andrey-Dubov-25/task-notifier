# CLAUDE.md

## Overview
Мини-приложение на Django: при назначении исполнителя на задачу ему отправляется
уведомление в Telegram. Отправка выполняется асинхронно через Celery (брокер — Redis).

## Stack
- Django 5.2 + Django REST Framework
- Celery 5.4 + Redis (брокер и backend)
- python-telegram-bot 21.x (async)
- python-dotenv (переменные из `.env`)
- pytest + pytest-django (все внешние вызовы мокаются)

## Layout (репозиторий `task-notifier`)
- `backend/backend/` — пакет настроек (`settings.py`, `urls.py`, `celery.py`)
- `backend/users/`
  - `models.py` — кастомная `User(AbstractUser)`, `AUTH_USER_MODEL = 'users.User'`
- `backend/tasks/`
  - `models.py` — `Task` (с переопределённым `save()`), `UserProfile`
    (хранит `telegram_chat_id`); `Task.Meta.ordering = ['-created_at', '-id']`
  - `serializers.py`, `views.py`, `urls.py` — DRF CRUD (`/api/tasks/`)
  - `tasks.py` — Celery-задача `send_task_notification(task_id)`
  - `services/telegram.py` — обёртка над `python-telegram-bot`
- `backend/pytest_tests/` — все тесты
- `docker-compose.yml` (в корне) — `redis` + `web` + `worker`
- `backend/Dockerfile` — образ для `web` и `worker`

## Environment (`backend/.env`, не коммитить!)
- `TELEGRAM_BOT_TOKEN` — токен из @BotFather
- `TELEGRAM_API_URL` — базовый URL API (по умолчанию `https://api.telegram.org/bot`)
- `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` — адреса Redis
- `DJANGO_SECRET_KEY`, `DEBUG`

## Commands (все из `d:/Dev/task-notifier/backend/`)
- `pip install -r requirements.txt`
- `python manage.py migrate`
- `python manage.py runserver`
- `celery -A backend worker -l info`          # воркер
- `pytest`                                     # все тесты

## Rules
- Токены и адреса API — **только** из env, никогда из кода.
- Уведомление ставится в очередь при смене `assignee` (пустой → пользователь,
  или другой → новый).
- Логика отправки — в `services/telegram.py`; Celery-задача только достаёт
  `Task` из БД и вызывает сервис.
- В тестах `.delay()` мокается, реальные сообщения не отправляются.
- `send_telegram_message`:
  - `Forbidden` / `BadRequest` / `Unauthorized` → логирует, возвращает `False`.
  - `NetworkError` / `TimedOut` / `RetryAfter` → оборачивает в
    `TelegramTransientError` и пробрасывает (ретраится Celery).
  - Любое другое исключение → логирует и пробрасывает.
- `send_task_notification` ретраится **только** при `TelegramTransientError`.
