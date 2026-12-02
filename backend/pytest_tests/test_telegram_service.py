from unittest.mock import patch

import pytest
from tasks.models import Task
from tasks.services import telegram


def _close_run(coro):
    """Закрывает корутину, чтобы не было RuntimeWarning 'never awaited'."""
    coro.close()
    return None


def test_send_returns_true_on_success(settings):
    """При наличии токена и chat_id отправка возвращает True."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'
    with (
        patch('tasks.services.telegram.Bot'),
        patch(
            'tasks.services.telegram.asyncio.run', side_effect=_close_run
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


def test_send_returns_false_on_exception(settings):
    """Исключение при отправке перехватывается, возвращается False."""
    settings.TELEGRAM_BOT_TOKEN = 'test-token'

    def _close_and_raise(coro):
        coro.close()
        raise Exception('boom')

    with patch(
        'tasks.services.telegram.asyncio.run', side_effect=_close_and_raise
    ):
        assert telegram.send_telegram_message('123', 'hi') is False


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
