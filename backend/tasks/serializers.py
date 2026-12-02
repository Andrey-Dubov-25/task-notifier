from rest_framework import serializers

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    """Сериализатор задачи: CRUD через `/api/tasks/`.

    `id`, `created_at`, `updated_at` доступны только для чтения — их
    выставляет сама модель. `assignee` — id пользователя; при смене
    значения `Task.save()` ставит уведомление в Celery.
    """

    class Meta:
        model = Task
        fields = [
            'id',
            'title',
            'description',
            'assignee',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
