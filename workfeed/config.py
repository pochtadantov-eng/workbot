from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# Same owner as the recruit bot by default.
DEFAULT_ADMIN_IDS = (8557314630,)
DEFAULT_ADMIN_USERNAMES = ("kopimastera",)


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    channel_id: str
    admin_ids: frozenset[int]
    admin_usernames: frozenset[str]

    def is_admin(self, user_id: int | None, username: str | None = None) -> bool:
        if user_id is not None and user_id in self.admin_ids:
            return True
        if username and username.lstrip("@").lower() in self.admin_usernames:
            return True
        return False


def _parse_ids(raw: str) -> frozenset[int]:
    values: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        values.add(int(part))
    return frozenset(values)


def _parse_usernames(raw: str) -> frozenset[str]:
    values: set[str] = set()
    for part in raw.split(","):
        part = part.strip().lstrip("@").lower()
        if part:
            values.add(part)
    return frozenset(values)


def load_settings() -> Settings:
    token = (
        os.getenv("WORKFEED_BOT_TOKEN", "").strip()
        or os.getenv("BOT_TOKEN", "").strip()
    )
    if not token:
        raise RuntimeError(
            "WORKFEED_BOT_TOKEN (or BOT_TOKEN) is required. "
            "Create a bot in @BotFather and put the token in .env"
        )

    channel = os.getenv("WORKFEED_CHANNEL_ID", "").strip()
    if not channel:
        raise RuntimeError(
            "WORKFEED_CHANNEL_ID is required — @channelusername or -100… chat id. "
            "Add the bot as admin of the channel with post rights."
        )

    ids_raw = os.getenv("ADMIN_IDS", "").strip()
    usernames_raw = os.getenv("ADMIN_USERNAMES", "").strip()
    admin_ids = _parse_ids(ids_raw) if ids_raw else frozenset(DEFAULT_ADMIN_IDS)
    admin_usernames = (
        _parse_usernames(usernames_raw)
        if usernames_raw
        else frozenset(DEFAULT_ADMIN_USERNAMES)
    )

    return Settings(
        bot_token=token,
        channel_id=channel,
        admin_ids=admin_ids,
        admin_usernames=admin_usernames,
    )
