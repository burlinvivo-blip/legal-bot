from __future__ import annotations

import logging

from aiogram import Bot
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from app.database import crud
from app.database.models import UserRole

logger = logging.getLogger(__name__)


async def safe_send_message(bot: Bot, chat_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id, text)
    except Exception as exc:  # pragma: no cover
        logger.warning("Не удалось отправить сообщение %s: %s", chat_id, exc)


async def notify_roles(
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
    *,
    text: str,
    roles: list[str],
    extra_ids: list[int] | None = None,
) -> None:
    recipients: set[int] = set(extra_ids or [])
    async with session_factory() as session:
        staff = await crud.list_staff(session, roles=roles)
        for user in staff:
            recipients.add(user.telegram_id)

    for chat_id in recipients:
        await safe_send_message(bot, chat_id, text)


async def notify_client(bot: Bot, telegram_id: int, text: str) -> None:
    await safe_send_message(bot, telegram_id, text)
