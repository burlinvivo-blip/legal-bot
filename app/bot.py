from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.handlers import admin, applications, client, faq, payments, start
from app.middlewares.auth_middleware import CurrentUserMiddleware


def build_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def build_dispatcher(
    *,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
) -> Dispatcher:
    dp = Dispatcher()
    dp["settings"] = settings
    dp["session_factory"] = session_factory

    current_user_middleware = CurrentUserMiddleware(session_factory)
    dp.message.outer_middleware(current_user_middleware)
    dp.callback_query.outer_middleware(current_user_middleware)

    dp.include_router(start.router)
    dp.include_router(applications.router)
    dp.include_router(payments.router)
    dp.include_router(faq.router)
    dp.include_router(client.router)
    dp.include_router(admin.router)
    return dp


async def set_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="cancel", description="Отменить текущее действие"),
        ]
    )
