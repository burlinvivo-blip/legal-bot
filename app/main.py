from __future__ import annotations

import asyncio
import logging

from app.bot import build_bot, build_dispatcher, set_bot_commands
from app.config import get_settings
from app.database import crud
from app.database.session import create_engine_and_session, init_db


async def bootstrap() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    engine, session_factory = create_engine_and_session(settings.database_url)
    await init_db(engine)

    async with session_factory() as session:
        await crud.seed_defaults(session, settings)

    bot = build_bot(settings)
    dp = build_dispatcher(settings=settings, session_factory=session_factory)
    await set_bot_commands(bot)

    await dp.start_polling(bot)


def main() -> None:
    asyncio.run(bootstrap())


if __name__ == "__main__":
    main()
