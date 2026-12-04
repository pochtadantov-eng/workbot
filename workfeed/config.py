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
    auto_post: bool
    interval_min_sec: int
    interval_max_sec: int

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


def _parse_bool(raw: str, default: bool = True) -> bool:
    value = raw.strip().lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "on", "y"}


def _parse_minutes(raw: str, default: int) -> int:
    raw = raw.strip()
    if not raw:
        return default
    return max(1, int(float(raw) * 60))


def load_settings() -> Settings:
    # Dedicated second bot — do NOT fall back to recruit BOT_TOKEN.
    token = os.getenv("WORKFEED_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "WORKFEED_BOT_TOKEN is required (отдельный бот из @BotFather). "
            "Не используй токен бота набора — это другой бот для другого канала."
        )

    channel = os.getenv("WORKFEED_CHANNEL_ID", "").strip()
    if not channel:
        raise RuntimeError(
            "WORKFEED_CHANNEL_ID is required — @channelusername или -100… "
            "Добавь этого бота админом канала с правом постить."
        )

    ids_raw = os.getenv("ADMIN_IDS", "").strip()
    usernames_raw = os.getenv("ADMIN_USERNAMES", "").strip()
    admin_ids = _parse_ids(ids_raw) if ids_raw else frozenset(DEFAULT_ADMIN_IDS)
    admin_usernames = (
        _parse_usernames(usernames_raw)
        if usernames_raw
        else frozenset(DEFAULT_ADMIN_USERNAMES)
    )

    auto_post = _parse_bool(os.getenv("WORKFEED_AUTO_POST", "1"), default=True)
    # Default: roughly every 40–90 minutes (looks less robotic).
    interval_min_sec = _parse_minutes(os.getenv("WORKFEED_INTERVAL_MIN_MINUTES", ""), 40)
    interval_max_sec = _parse_minutes(os.getenv("WORKFEED_INTERVAL_MAX_MINUTES", ""), 90)
    if interval_max_sec < interval_min_sec:
        interval_min_sec, interval_max_sec = interval_max_sec, interval_min_sec

    return Settings(
        bot_token=token,
        channel_id=channel,
        admin_ids=admin_ids,
        admin_usernames=admin_usernames,
        auto_post=auto_post,
        interval_min_sec=interval_min_sec,
        interval_max_sec=interval_max_sec,
    )
