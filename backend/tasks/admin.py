from django.contrib import admin

from .models import Task, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """Админка профилей: user и привязанный telegram_chat_id."""

    list_display = ('user', 'telegram_chat_id')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Админка задач: заголовок, исполнитель и дата создания."""

    list_display = ('title', 'assignee', 'created_at')
