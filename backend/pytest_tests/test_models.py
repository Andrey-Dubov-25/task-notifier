import pytest
from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_task_str():
    """str(Task) возвращает заголовок задачи."""
    task = Task.objects.create(title='Write tests')
    assert str(task) == 'Write tests'


def test_task_ordering_newest_first():
    """
    Список задач отсортирован по убыванию created_at, при равенстве — по id.
    """
    Task.objects.create(title='first')
    Task.objects.create(title='second')
    titles = list(Task.objects.values_list('title', flat=True))
    assert titles == ['second', 'first']
