from rest_framework import viewsets

from .models import Task
from .serializers import TaskSerializer


class TaskViewSet(viewsets.ModelViewSet):
    """CRUD для задач через `/api/tasks/`."""

    queryset = Task.objects.select_related('assignee').all()
    serializer_class = TaskSerializer
