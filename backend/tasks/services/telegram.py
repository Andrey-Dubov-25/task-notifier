import asyncio
import logging

from django.conf import settings
from telegram import Bot
from telegram.error import (
    BadRequest,
    Forbidden,
    NetworkError,
    RetryAfter,
    TimedOut,
)

logger = logging.getLogger(__name__)


class TelegramTransientError(Exception):
    """Временная ошибка Telegram — имеет смысл ретраить через Celery."""


def send_telegram_message(chat_id: str, text: str) -> bool:
    """
    Отправляет сообщение в Telegram.

    Возвращает True при успехе, False — при постоянной ошибке
    (Forbidden/BadRequest/Unauthorized).

    Временные ошибки (NetworkError/TimedOut/RetryAfter) оборачиваются
    в TelegramTransientError и пробрасываются — их ловит autoretry_for
    в Celery-задаче.
    """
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
    except (Forbidden, BadRequest) as exc:
        # Постоянные ошибки: бот заблокирован, неверный chat_id, плохой запрос.
        # Ретраить бессмысленно — возвращаем False.
        logger.exception(
            'telegram: permanent error for chat_id=%s: %s', chat_id, exc
        )
        return False
    except RetryAfter as exc:
        # Telegram явно просит подождать — это транзиентная ошибка.
        raise TelegramTransientError(
            f'RetryAfter: {exc.retry_after}s'
        ) from exc
    except (NetworkError, TimedOut) as exc:
        # Сетевые сбои — ретраить.
        raise TelegramTransientError(str(exc)) from exc
    except Exception:
        # Неизвестная ошибка — это баг, не глотаем.
        logger.exception('telegram: unexpected error for chat_id=%s', chat_id)
        raise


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
