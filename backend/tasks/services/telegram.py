import asyncio
import logging

from django.conf import settings
from telegram import Bot

logger = logging.getLogger(__name__)


def send_telegram_message(chat_id: str, text: str) -> bool:
    """Отправляет сообщение в Telegram. Возвращает True при успехе."""
    if not chat_id:
        logger.warning('telegram: empty chat_id, skipping')
        return False
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning('telegram: TELEGRAM_BOT_TOKEN is not set, skipping')
        return False

    async def _send() -> None:
        async with Bot(
            token=settings.TELEGRAM_BOT_TOKEN,
            base_url=settings.TELEGRAM_API_URL,
        ) as bot:
            await bot.send_message(chat_id=chat_id, text=text)

    try:
        asyncio.run(_send())
        return True
    except Exception:
        logger.exception('telegram: failed to send to chat_id=%s', chat_id)
        return False


def notify_task_assigned(task) -> bool:
    """Отправляет уведомление исполнителю о назначенной задаче."""
    if not task.assignee:
        return False
    profile = getattr(task.assignee, 'profile', None)
    chat_id = getattr(profile, 'telegram_chat_id', '') if profile else ''
    if not chat_id:
        logger.info(
            'telegram: assignee %s has no telegram_chat_id, skipping',
            task.assignee_id,
        )
        return False
    text = f'📌 Вам назначена задача: «{task.title}»'
    return send_telegram_message(chat_id, text)
