"""Post to the channel via a Premium user account (Telethon).

Bot API strips custom emoji in channels; a user client keeps them.
"""

from __future__ import annotations

import logging
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

from workfeed.html_entities import html_to_telethon

log = logging.getLogger(__name__)


class UserChannelPoster:
    """Optional Telethon client that posts HTML with <tg-emoji> into a channel."""

    def __init__(
        self,
        *,
        api_id: int,
        api_hash: str,
        session: str,
        channel_id: str,
        session_is_string: bool = False,
    ) -> None:
        self.channel_id = channel_id
        if session_is_string:
            self.client = TelegramClient(StringSession(session), api_id, api_hash)
        else:
            path = Path(session).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            self.client = TelegramClient(str(path), api_id, api_hash)
        self._started = False

    @property
    def enabled(self) -> bool:
        return True

    async def start(self) -> None:
        if self._started:
            return
        await self.client.connect()
        if not await self.client.is_user_authorized():
            await self.client.disconnect()
            raise RuntimeError(
                "User session is not authorized. "
                "Запусти: python -m workfeed.user_login"
            )
        me = await self.client.get_me()
        log.info(
            "Telethon user poster ON as @%s id=%s → %s",
            getattr(me, "username", None) or "?",
            me.id,
            self.channel_id,
        )
        self._started = True

    async def stop(self) -> None:
        if self._started and self.client.is_connected():
            await self.client.disconnect()
        self._started = False

    async def send_html(self, html: str) -> None:
        if not self._started:
            await self.start()
        text, entities = html_to_telethon(html)
        await self.client.send_message(
            self.channel_id,
            text,
            formatting_entities=entities or None,
            link_preview=False,
        )


def build_user_poster_from_env(
    *,
    channel_id: str,
    api_id: int | None,
    api_hash: str | None,
    session_string: str | None,
    session_path: str | None,
) -> UserChannelPoster | None:
    if not api_id or not api_hash:
        return None
    if session_string:
        return UserChannelPoster(
            api_id=api_id,
            api_hash=api_hash,
            session=session_string,
            channel_id=channel_id,
            session_is_string=True,
        )
    if session_path:
        path = Path(session_path).expanduser()
        # Session file may be created by user_login; still wire the poster.
        return UserChannelPoster(
            api_id=api_id,
            api_hash=api_hash,
            session=str(path),
            channel_id=channel_id,
            session_is_string=False,
        )
    return None
