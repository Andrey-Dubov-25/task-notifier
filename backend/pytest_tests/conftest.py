import pytest
from django.contrib.auth import get_user_model
from tasks.models import Task, UserProfile

User = get_user_model()


@pytest.fixture
def user(db):
    """Создаёт тестового пользователя с username='alice' и паролем 'pass'."""
    return User.objects.create_user(username='alice', password='pass')


@pytest.fixture
def profile(user) -> UserProfile:
    """Создаёт профиль для `user` с привязанным Telegram chat_id='12345'."""
    return UserProfile.objects.create(user=user, telegram_chat_id='12345')


@pytest.fixture
def task(db) -> Task:
    """
    Создаёт задачу без исполнителя — уведомление при создании не отправляется.
    """
    return Task.objects.create(title='Initial')
