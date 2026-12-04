from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field

from aiogram import Bot

from workfeed.config import Settings
from workfeed.store import WorkfeedStore
from workfeed.templates import load_usernames, render_random_post

log = logging.getLogger(__name__)


@dataclass
class AutoPoster:
    """Background loop: same template, random fields within daily username caps."""

    settings: Settings
    store: WorkfeedStore
    paused: bool = False
    _task: asyncio.Task | None = field(default=None, repr=False)

    @property
    def interval_min_sec(self) -> int:
        return self.store.interval_min_minutes * 60

    @property
    def interval_max_sec(self) -> int:
        return self.store.interval_max_minutes * 60

    def start(self, bot: Bot) -> None:
        if not self.settings.auto_post:
            log.info("Auto-post disabled (WORKFEED_AUTO_POST=0)")
            return
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._loop(bot), name="workfeed-auto-post")
        log.info(
            "Auto-post ON every %s–%s min → %s",
            self.store.interval_min_minutes,
            self.store.interval_max_minutes,
            self.settings.channel_id,
        )

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    def pick_username(self) -> str | None:
        pool = load_usernames()
        eligible = self.store.eligible_usernames(pool)
        if not eligible:
            return None
        return random.choice(eligible)

    async def publish_once(self, bot: Bot) -> str:
        username = self.pick_username()
        if username is None:
            raise RuntimeError(
                "Сегодня все юзернеймы уже на максимуме профитов. "
                "Подними лимиты или подожди завтра."
            )
        text = render_random_post(username=username)
        await bot.send_message(
            self.settings.channel_id,
            text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        self.store.record_post(username)
        log.info("Published work post for %s to %s", username, self.settings.channel_id)
        return text

    async def _loop(self, bot: Bot) -> None:
        await asyncio.sleep(5)
        while True:
            delay = random.randint(self.interval_min_sec, self.interval_max_sec)
            log.info("Next auto-post in %s sec (paused=%s)", delay, self.paused)
            await asyncio.sleep(delay)
            if self.paused:
                continue
            try:
                await self.publish_once(bot)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Auto-post failed; will retry after next interval")
