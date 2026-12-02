from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Default admin from the project owner account used during setup.
DEFAULT_ADMIN_IDS = (8557314630,)
DEFAULT_ADMIN_USERNAMES = ("kopimastera",)


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    admin_usernames: frozenset[str]
    database_path: Path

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
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is required. Copy .env.example to .env and set it.")

    ids_raw = os.getenv("ADMIN_IDS", "").strip()
    usernames_raw = os.getenv("ADMIN_USERNAMES", "").strip()
    legacy_chat = os.getenv("ADMIN_CHAT_ID", "").strip()

    admin_ids = _parse_ids(ids_raw) if ids_raw else frozenset(DEFAULT_ADMIN_IDS)
    if legacy_chat:
        admin_ids = frozenset(set(admin_ids) | {int(legacy_chat)})

    admin_usernames = (
        _parse_usernames(usernames_raw)
        if usernames_raw
        else frozenset(DEFAULT_ADMIN_USERNAMES)
    )

    db_path = Path(os.getenv("DATABASE_PATH", "data/applications.db")).expanduser()
    return Settings(
        bot_token=token,
        admin_ids=admin_ids,
        admin_usernames=admin_usernames,
        database_path=db_path,
    )
