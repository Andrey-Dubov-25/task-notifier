from unittest.mock import patch

import pytest
from django.db import transaction
from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_notification_scheduled_on_create_with_assignee(
    user, profile, django_capture_on_commit_callbacks
):
    """
    Создание задачи с assignee ставит уведомление в очередь после коммита.
    """
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            created = Task.objects.create(title='A', assignee=user)
    delay.assert_called_once_with(created.pk)


def test_no_notification_on_create_without_assignee(
    django_capture_on_commit_callbacks,
):
    """Создание задачи без assignee не ставит уведомление в очередь."""
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            Task.objects.create(title='B')
    delay.assert_not_called()


def test_notification_scheduled_on_assignee_change(
    task, user, profile, django_capture_on_commit_callbacks
):
    """
    Смена assignee у существующей задачи ставит уведомление в очередь после
    коммита.
    """
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            task.assignee = user
            task.save()
    delay.assert_called_once_with(task.pk)


def test_no_notification_when_assignee_unchanged(
    user, profile, django_capture_on_commit_callbacks
):
    """Повторное сохранение без смены assignee не дёргает Celery."""
    with patch('tasks.tasks.send_task_notification.delay'):
        with django_capture_on_commit_callbacks(execute=True):
            created = Task.objects.create(title='D', assignee=user)

    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            created.title = 'D updated'
            created.save()
    delay.assert_not_called()


def test_delay_not_called_before_commit(
    user, profile, django_capture_on_commit_callbacks
):
    """
    До коммита транзакции .delay() ещё не вызван — колбэк только
    зарегистрирован.

    Падает без transaction.on_commit: .delay() вызывается прямо в create().
    """
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks() as callbacks:
            Task.objects.create(title='A', assignee=user)

            delay.assert_not_called()

        assert len(callbacks) == 1
        delay.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_notification_not_sent_on_rollback(user, profile):
    """
    Откат транзакции отменяет уведомление — .delay() не вызывается.

    Падает без transaction.on_commit: .delay() вызывается до отката.
    """
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                Task.objects.create(title='Will rollback', assignee=user)
                raise RuntimeError('boom')

    delay.assert_not_called()
