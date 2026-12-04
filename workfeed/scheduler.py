from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field

from aiogram import Bot

from workfeed.config import Settings
from workfeed.templates import render_random_post

log = logging.getLogger(__name__)


@dataclass
class AutoPoster:
    """Background loop: same template, random username/direction/amount/time."""

    settings: Settings
    paused: bool = False
    _task: asyncio.Task | None = field(default=None, repr=False)

    def start(self, bot: Bot) -> None:
        if not self.settings.auto_post:
            log.info("Auto-post disabled (WORKFEED_AUTO_POST=0)")
            return
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._loop(bot), name="workfeed-auto-post")
        log.info(
            "Auto-post ON every %s–%s min → %s",
            self.settings.interval_min_sec // 60,
            self.settings.interval_max_sec // 60,
            self.settings.channel_id,
        )

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    async def publish_once(self, bot: Bot) -> str:
        text = render_random_post()
        await bot.send_message(
            self.settings.channel_id,
            text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        log.info("Published work post to %s", self.settings.channel_id)
        return text

    async def _loop(self, bot: Bot) -> None:
        # Small startup delay so polling is up first.
        await asyncio.sleep(5)
        while True:
            delay = random.randint(
                self.settings.interval_min_sec,
                self.settings.interval_max_sec,
            )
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
