import logging

from celery import shared_task

from .models import Task
from .services.telegram import TelegramTransientError, notify_task_assigned

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(TelegramTransientError,),
    retry_backoff=5,
    retry_kwargs={'max_retries': 3},
)
def send_task_notification(self, task_id: int) -> bool:
    """Отправляет уведомление в Telegram о назначенной задаче.

    Ретраится только при TelegramTransientError (NetworkError/TimedOut/
    RetryAfter). Постоянные ошибки (Forbidden/BadRequest/Unauthorized)
    возвращают False и не ретраятся. Неизвестные исключения валят задачу.
    """
    try:
        task = Task.objects.select_related(
            'assignee', 'assignee__profile'
        ).get(pk=task_id)
    except Task.DoesNotExist:
        logger.warning('celery: task %s not found', task_id)
        return False
    return notify_task_assigned(task)
