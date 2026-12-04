from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from workfeed.config import load_settings
from workfeed.handlers import router
from workfeed.scheduler import AutoPoster
from workfeed.store import WorkfeedStore


async def run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = load_settings()
    store = WorkfeedStore.load(
        settings.store_path,
        interval_min_minutes=settings.interval_min_minutes,
        interval_max_minutes=settings.interval_max_minutes,
        default_min=settings.daily_min,
        default_max=settings.daily_max,
    )
    poster = AutoPoster(settings=settings, store=store)

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher["settings"] = settings
    dispatcher["store"] = store
    dispatcher["poster"] = poster
    dispatcher.include_router(router)

    logging.getLogger(__name__).info(
        "SEPARATE workfeed bot → channel=%s auto=%s interval=%s-%s min "
        "daily=%s-%s store=%s",
        settings.channel_id,
        settings.auto_post,
        store.interval_min_minutes,
        store.interval_max_minutes,
        store.default_limits.min_posts,
        store.default_limits.max_posts,
        settings.store_path,
    )

    poster.start(bot)
    try:
        await dispatcher.start_polling(bot)
    finally:
        poster.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
