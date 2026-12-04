from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field

from aiogram import Bot

from workfeed.config import Settings
from workfeed.store import WorkfeedStore
from workfeed.templates import AMOUNT_CHOICES, load_usernames, render_random_post

log = logging.getLogger(__name__)


@dataclass
class AutoPoster:
    """Background loop: same template, amounts in $ within daily username caps."""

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

    def pick_username_and_amount(self) -> tuple[str, int] | None:
        pool = load_usernames()
        smallest = min(AMOUNT_CHOICES)
        eligible = self.store.eligible_usernames(pool, min_amount=smallest)
        if not eligible:
            return None
        username = random.choice(eligible)
        room = self.store.room_today(username)
        choices = [a for a in AMOUNT_CHOICES if a <= room]
        if not choices:
            return None
        return username, random.choice(choices)

    async def publish_once(self, bot: Bot) -> str:
        picked = self.pick_username_and_amount()
        if picked is None:
            raise RuntimeError(
                "Сегодня все юзернеймы уже на максимуме $. "
                "Подними лимиты или подожди завтра."
            )
        username, amount = picked
        text, amount_int = render_random_post(
            username=username,
            amount=amount,
            template=self.store.post_template,
        )
        await bot.send_message(
            self.settings.channel_id,
            text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        self.store.record_amount(username, amount_int)
        log.info(
            "Published $%s for %s to %s",
            amount_int,
            username,
            self.settings.channel_id,
        )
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
