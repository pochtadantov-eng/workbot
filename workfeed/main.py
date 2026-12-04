from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from workfeed.config import load_settings
from workfeed.handlers import router
from workfeed.scheduler import AutoPoster


async def run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = load_settings()
    poster = AutoPoster(settings=settings)

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher["settings"] = settings
    dispatcher["poster"] = poster
    dispatcher.include_router(router)

    logging.getLogger(__name__).info(
        "SEPARATE workfeed bot → channel=%s auto=%s interval=%s-%s min admins=%s",
        settings.channel_id,
        settings.auto_post,
        settings.interval_min_sec // 60,
        settings.interval_max_sec // 60,
        sorted(settings.admin_ids),
    )

    # Start background auto-poster alongside polling.
    poster.start(bot)
    try:
        await dispatcher.start_polling(bot)
    finally:
        poster.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
