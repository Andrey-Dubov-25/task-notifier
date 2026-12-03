from django.contrib.auth import get_user_model
from django.db import models, transaction

User = get_user_model()


class UserProfile(models.Model):
    """Профиль пользователя с привязанным Telegram chat_id."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='пользователь',
    )
    telegram_chat_id = models.CharField(
        max_length=64,
        blank=True,
        default='',
        verbose_name='Telegram chat id',
        help_text=(
            'Числовой id из @userinfobot или getUpdates. Оставьте пустым, '
            'если уведомления не нужны.'
        ),
    )

    class Meta:
        verbose_name = 'профиль'
        verbose_name_plural = 'профили'

    def __str__(self) -> str:
        return f"{self.user.username} (chat_id={self.telegram_chat_id or '—'})"


class Task(models.Model):
    """Задача с опциональным исполнителем.

    При назначении или смене исполнителя ставит уведомление в очередь Celery.
    """

    title = models.CharField(max_length=255, verbose_name='заголовок')
    description = models.TextField(blank=True, verbose_name='описание')
    assignee = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tasks',
        verbose_name='исполнитель',
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='создана'
    )
    updated_at = models.DateTimeField(auto_now=True, verbose_name='обновлена')

    class Meta:
        ordering = ['-created_at', '-id']
        verbose_name = 'задача'
        verbose_name_plural = 'задачи'

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        """Сохраняет задачу и при смене исполнителя ставит уведомление в
        Celery.

        Отправка планируется через `transaction.on_commit`, чтобы уведомление
        не ушло, если транзакция откатится. Вне транзакции колбэк срабатывает
        сразу после `save()`.
        """
        from .tasks import send_task_notification

        previous_assignee_id = None
        if self.pk and not self._state.adding:
            previous_assignee_id = (
                Task.objects.filter(pk=self.pk)
                .values_list('assignee_id', flat=True)
                .first()
            )

        super().save(*args, **kwargs)

        if self.assignee_id and self.assignee_id != previous_assignee_id:
            task_pk = self.pk
            transaction.on_commit(
                lambda: send_task_notification.delay(task_pk)
            )
