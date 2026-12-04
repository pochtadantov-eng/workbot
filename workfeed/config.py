from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DEFAULT_ADMIN_IDS = (8557314630,)
DEFAULT_ADMIN_USERNAMES = ("kopimastera",)


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    channel_id: str
    admin_ids: frozenset[int]
    admin_usernames: frozenset[str]
    auto_post: bool
    interval_min_minutes: int
    interval_max_minutes: int
    daily_min: int
    daily_max: int
    store_path: Path
    # Optional Premium user client (Telethon) — keeps custom emoji in channels.
    tg_api_id: int | None
    tg_api_hash: str | None
    tg_session_string: str | None
    tg_session_path: Path | None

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
        if part:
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


def _parse_int(raw: str, default: int) -> int:
    raw = raw.strip()
    if not raw:
        return default
    return int(raw)


def load_settings() -> Settings:
    token = os.getenv("WORKFEED_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "WORKFEED_BOT_TOKEN is required (отдельный бот из @BotFather)."
        )

    channel = os.getenv("WORKFEED_CHANNEL_ID", "").strip()
    if not channel:
        raise RuntimeError(
            "WORKFEED_CHANNEL_ID is required — @channelusername или -100…"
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
    interval_min = max(1, _parse_int(os.getenv("WORKFEED_INTERVAL_MIN_MINUTES", ""), 40))
    interval_max = max(1, _parse_int(os.getenv("WORKFEED_INTERVAL_MAX_MINUTES", ""), 90))
    if interval_max < interval_min:
        interval_min, interval_max = interval_max, interval_min

    daily_min = max(0, _parse_int(os.getenv("WORKFEED_DAILY_MIN", ""), 100))
    daily_max = max(0, _parse_int(os.getenv("WORKFEED_DAILY_MAX", ""), 800))
    if daily_max < daily_min:
        daily_min, daily_max = daily_max, daily_min

    store_path = Path(
        os.getenv("WORKFEED_STORE_PATH", "data/workfeed_settings.json")
    ).expanduser()

    api_id_raw = os.getenv("WORKFEED_TG_API_ID", "").strip()
    tg_api_id = int(api_id_raw) if api_id_raw else None
    tg_api_hash = os.getenv("WORKFEED_TG_API_HASH", "").strip() or None
    tg_session_string = os.getenv("WORKFEED_TG_SESSION", "").strip() or None
    session_path_raw = os.getenv(
        "WORKFEED_TG_SESSION_PATH", "data/workfeed_user"
    ).strip()
    tg_session_path = Path(session_path_raw).expanduser() if session_path_raw else None

    return Settings(
        bot_token=token,
        channel_id=channel,
        admin_ids=admin_ids,
        admin_usernames=admin_usernames,
        auto_post=auto_post,
        interval_min_minutes=interval_min,
        interval_max_minutes=interval_max,
        daily_min=daily_min,
        daily_max=daily_max,
        store_path=store_path,
        tg_api_id=tg_api_id,
        tg_api_hash=tg_api_hash,
        tg_session_string=tg_session_string,
        tg_session_path=tg_session_path,
    )
