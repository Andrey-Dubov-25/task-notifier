from unittest.mock import patch

import pytest
from tasks.models import Task
from tasks.services.telegram import TelegramTransientError
from tasks.tasks import send_task_notification

pytestmark = pytest.mark.django_db


def test_task_calls_notify(task, user, profile):
    """
    Celery-задача достаёт Task по id и передаёт её в notify_task_assigned.
    """
    # .update() обходит Task.save() и не дёргает Celery
    Task.objects.filter(pk=task.pk).update(assignee=user)
    task.refresh_from_db()

    with patch('tasks.tasks.notify_task_assigned', return_value=True) as mock:
        result = send_task_notification(task.pk)

    assert result is True
    mock.assert_called_once()
    called_task = mock.call_args[0][0]
    assert called_task.pk == task.pk


def test_task_missing_id_returns_false():
    """Если задачи с таким id нет, задача возвращает False и не падает."""
    assert send_task_notification(99999) is False


def test_task_retries_on_transient_error(task, user, profile, settings):
    """
    При TelegramTransientError задача ретраится, а не молча возвращает False.
    """
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CELERY_TASK_EAGER_PROPAGATES = False

    Task.objects.filter(pk=task.pk).update(assignee=user)
    task.refresh_from_db()

    with patch(
        'tasks.tasks.notify_task_assigned',
        side_effect=[TelegramTransientError('net'), True],
    ) as mock:
        result = send_task_notification.apply(args=[task.pk])

    assert result.successful() is True
    assert mock.call_count == 2
