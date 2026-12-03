from unittest.mock import patch

import pytest
from rest_framework.test import APIClient
from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_create_task_with_assignee_schedules_celery(
    user, profile, django_capture_on_commit_callbacks
):
    """
    POST с assignee создаёт задачу и ставит уведомление в очередь после
    коммита.
    """
    client = APIClient()
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            resp = client.post(
                '/api/tasks/',
                {'title': 'New task', 'assignee': user.id},
                format='json',
            )
    assert resp.status_code == 201
    delay.assert_called_once()


def test_create_task_without_assignee_skips_celery(
    django_capture_on_commit_callbacks,
):
    """POST без assignee создаёт задачу, но не дёргает Celery."""
    client = APIClient()
    with patch('tasks.tasks.send_task_notification.delay') as delay:
        with django_capture_on_commit_callbacks(execute=True):
            resp = client.post(
                '/api/tasks/', {'title': 'Nobody'}, format='json'
            )
    assert resp.status_code == 201
    delay.assert_not_called()


def test_list_tasks(user, profile, django_capture_on_commit_callbacks):
    """GET /api/tasks/ возвращает список всех задач."""
    with patch('tasks.tasks.send_task_notification.delay'):
        with django_capture_on_commit_callbacks(execute=True):
            Task.objects.create(title='t1', assignee=user)
    client = APIClient()
    resp = client.get('/api/tasks/')
    assert resp.status_code == 200
    assert len(resp.json()) == 1
