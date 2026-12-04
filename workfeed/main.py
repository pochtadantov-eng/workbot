from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from workfeed.config import load_settings
from workfeed.handlers import router
from workfeed.scheduler import AutoPoster
from workfeed.store import WorkfeedStore
from workfeed.user_poster import build_user_poster_from_env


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

    user_poster = build_user_poster_from_env(
        channel_id=settings.channel_id,
        api_id=settings.tg_api_id,
        api_hash=settings.tg_api_hash,
        session_string=settings.tg_session_string,
        session_path=str(settings.tg_session_path) if settings.tg_session_path else None,
    )
    poster = AutoPoster(settings=settings, store=store, user_poster=user_poster)

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher["settings"] = settings
    dispatcher["store"] = store
    dispatcher["poster"] = poster
    dispatcher.include_router(router)

    logging.getLogger(__name__).info(
        "SEPARATE workfeed bot → channel=%s auto=%s interval=%s-%s min "
        "daily=%s-%s store=%s user_poster=%s",
        settings.channel_id,
        settings.auto_post,
        store.interval_min_minutes,
        store.interval_max_minutes,
        store.default_limits.min_usd,
        store.default_limits.max_usd,
        settings.store_path,
        bool(user_poster),
    )

    if user_poster is not None:
        try:
            await user_poster.start()
        except Exception:
            logging.getLogger(__name__).exception(
                "User poster failed to start — channel posts may lose premium emoji"
            )
            poster.user_poster = None

    poster.start(bot)
    try:
        await dispatcher.start_polling(bot)
    finally:
        poster.stop()
        if user_poster is not None:
            await user_poster.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
