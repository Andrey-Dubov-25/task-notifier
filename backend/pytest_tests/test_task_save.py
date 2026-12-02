from unittest.mock import patch

import pytest
from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_notification_scheduled_on_create_with_assignee(user, profile):
    """Создание задачи с assignee ставит уведомление в очередь."""
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        created = Task.objects.create(title='A', assignee=user)
    delay.assert_called_once_with(created.pk)


def test_no_notification_on_create_without_assignee():
    """Создание задачи без assignee не ставит уведомление в очередь."""
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        Task.objects.create(title='B')
    delay.assert_not_called()


def test_notification_scheduled_on_assignee_change(task, user, profile):
    """Смена assignee у существующей задачи ставит уведомление в очередь."""
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        task.assignee = user
        task.save()
    delay.assert_called_once_with(task.pk)


def test_no_notification_when_assignee_unchanged(user, profile):
    """Повторное сохранение без смены assignee не дёргает Celery."""
    with patch('tasks.tasks.send_task_notification.delay'):
        created = Task.objects.create(title='D', assignee=user)

    with patch('tasks.tasks.send_task_notification.delay') as delay:
        created.title = 'D updated'
        created.save()
    delay.assert_not_called()
