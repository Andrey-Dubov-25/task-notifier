from unittest.mock import patch

import pytest
from tasks.models import Task
from tasks.services import telegram
from tasks.services.telegram import TelegramTransientError
from telegram.error import (
    BadRequest,
    Forbidden,
    NetworkError,
    RetryAfter,
    TimedOut,
)


def _close_and_raise(exc):
    """side_effect для мока asyncio.run: закрывает корутину и поднимает exc."""

    def _inner(coro):
        coro.close()
        raise exc

    return _inner


def test_send_returns_true_on_success(settings):
    """При наличии токена и chat_id отправка возвращает True."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with (
        patch('tasks.services.telegram.Bot'),
        patch(
            'tasks.services.telegram.asyncio.run', side_effect=_close_and_raise
        ) as run,
    ):
        assert telegram.send_telegram_message('123', 'hi') is True
    run.assert_called_once()


def test_send_returns_false_without_chat_id(settings):
    """Пустой chat_id — отправка пропускается, возвращается False."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    assert telegram.send_telegram_message('', 'hi') is False


def test_send_returns_false_without_token(settings):
    """
    Пустой TELEGRAM_BOT_TOKEN — отправка пропускается, возвращается False.
    """
    settings.TELEGRAM_BOT_TOKEN = ''
    assert telegram.send_telegram_message('123', 'hi') is False


def test_send_returns_false_on_forbidden(settings):
    """Forbidden — постоянная ошибка: False, без проброса."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with patch(
        'tasks.services.telegram.asyncio.run',
        side_effect=_close_and_raise(Forbidden('bot was blocked')),
    ):
        assert telegram.send_telegram_message('123', 'hi') is False


def test_send_returns_false_on_bad_request(settings):
    """BadRequest — постоянная ошибка: False, без проброса."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with patch(
        'tasks.services.telegram.asyncio.run',
        side_effect=_close_and_raise(BadRequest('chat not found')),
    ):
        assert telegram.send_telegram_message('123', 'hi') is False


@pytest.mark.parametrize(
    'exc',
    [
        NetworkError('connection reset'),
        TimedOut('timeout'),
        RetryAfter(5),
    ],
)
def test_send_raises_transient_on_retryable_error(settings, exc):
    """NetworkError/TimedOut/RetryAfter → TelegramTransientError."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with patch(
        'tasks.services.telegram.asyncio.run',
        side_effect=_close_and_raise(exc),
    ):
        with pytest.raises(TelegramTransientError):
            telegram.send_telegram_message('123', 'hi')


def test_send_raises_on_unexpected_error(settings):
    """Неизвестное исключение не глотается — пробрасывается наверх."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with patch(
        'tasks.services.telegram.asyncio.run',
        side_effect=_close_and_raise(RuntimeError('boom')),
    ):
        with pytest.raises(RuntimeError, match='boom'):
            telegram.send_telegram_message('123', 'hi')


@pytest.mark.django_db
def test_notify_task_assigned_calls_send(task, user, profile):
    """
    notify_task_assigned берёт chat_id из профиля и шлёт сообщение с
    заголовком.
    """
    # .update() обходит save() и не дёргает Celery
    Task.objects.filter(pk=task.pk).update(assignee=user)
    task.refresh_from_db()

    with patch(
        'tasks.services.telegram.send_telegram_message', return_value=True
    ) as m:
        assert telegram.notify_task_assigned(task) is True

    args, _ = m.call_args
    assert args[0] == '12345'
    assert 'Initial' in args[1]


@pytest.mark.django_db
def test_notify_returns_false_without_profile(user):
    """Без UserProfile у исполнителя notify_task_assigned возвращает False."""
    # .create() с assignee дёрнет save() → Celery. Мокаем.
    with patch('tasks.tasks.send_task_notification.delay'):
        t = Task.objects.create(title='No profile', assignee=user)

    assert telegram.notify_task_assigned(t) is False
