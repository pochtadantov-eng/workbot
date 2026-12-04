"""Post templates and random field pools for channel work reports."""

from __future__ import annotations

import os
import random
from datetime import datetime, timezone

WELCOME = (
    "📢 <b>GREEN PROJECT — ворк-лента</b>\n"
    "\n"
    "Бот сам собирает пост по шаблону: юзернейм, направление, сумма и время.\n"
    "\n"
    "Жми <b>🎲 Рандом пост</b> → проверь превью → <b>В канал</b>.\n"
    "Или <b>✍️ Свой пост</b>, если нужен ручной текст/фото."
)

POST_HINT = (
    "✍️ Пришли свой пост для канала (текст / фото / видео).\n"
    "\n"
    "Отмена: /cancel"
)

PREVIEW_PREFIX = "👁 Превью — так уйдёт в канал:\n\n"

# Only these fields change between posts.
POST_TEMPLATE = (
    "💰 <b>ВОРК</b>\n"
    "\n"
    "👤 Воркер: {username}\n"
    "📂 Направление: <b>{direction}</b>\n"
    "💵 Сумма: <b>${amount}</b>\n"
    "🕐 Время: {time}\n"
    "\n"
    "GREEN PROJECT"
)

DEFAULT_DIRECTIONS = (
    "Heleket REF",
    "XROCKET | Cryptobot",
    "Яндекс",
)

DEFAULT_USERNAMES = (
    "@kopimastera",
    "@Taynodaro",
)

# Realistic-looking amounts (USD).
AMOUNT_CHOICES = (
    45,
    60,
    75,
    90,
    110,
    130,
    150,
    180,
    200,
    240,
    280,
    320,
    380,
    420,
    500,
    560,
    640,
    720,
    850,
)


def _split_csv(raw: str) -> tuple[str, ...]:
    items = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            items.append(part)
    return tuple(items)


def load_usernames() -> tuple[str, ...]:
    raw = os.getenv("WORKFEED_USERNAMES", "").strip()
    if raw:
        names = []
        for item in _split_csv(raw):
            if not item.startswith("@"):
                item = "@" + item.lstrip("@")
            names.append(item)
        return tuple(names) or DEFAULT_USERNAMES
    return DEFAULT_USERNAMES


def load_directions() -> tuple[str, ...]:
    raw = os.getenv("WORKFEED_DIRECTIONS", "").strip()
    if raw:
        return _split_csv(raw) or DEFAULT_DIRECTIONS
    return DEFAULT_DIRECTIONS


def _random_time_label(now: datetime | None = None) -> str:
    """Human time label: today clock or «N мин/ч назад»."""
    now = now or datetime.now(timezone.utc)
    mode = random.choice(("clock", "ago_min", "ago_hour"))
    if mode == "clock":
        # Daytime work hours feel natural.
        hour = random.randint(9, 23)
        minute = random.choice((0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55))
        return f"сегодня в {hour:02d}:{minute:02d}"
    if mode == "ago_min":
        mins = random.choice((5, 10, 15, 20, 25, 30, 40, 45, 50))
        return f"{mins} мин назад"
    hours = random.choice((1, 2, 3, 4, 5))
    return f"{hours} ч назад"


def random_work_fields(
    *,
    usernames: tuple[str, ...] | None = None,
    directions: tuple[str, ...] | None = None,
    now: datetime | None = None,
) -> dict[str, str]:
    users = usernames or load_usernames()
    dirs = directions or load_directions()
    amount = random.choice(AMOUNT_CHOICES)
    return {
        "username": random.choice(users),
        "direction": random.choice(dirs),
        "amount": str(amount),
        "time": _random_time_label(now),
    }


def render_random_post(
    *,
    usernames: tuple[str, ...] | None = None,
    directions: tuple[str, ...] | None = None,
    now: datetime | None = None,
    template: str | None = None,
) -> str:
    fields = random_work_fields(
        usernames=usernames, directions=directions, now=now
    )
    tmpl = template or os.getenv("WORKFEED_POST_TEMPLATE", "").strip() or POST_TEMPLATE
    try:
        return tmpl.format(**fields)
    except KeyError:
        # Custom template missing a key — fall back to built-in.
        return POST_TEMPLATE.format(**fields)


def format_work_post(body: str) -> str:
    """Wrap a manual free-form body (legacy / custom posts)."""
    text = (body or "").strip()
    if not text:
        return "💰 <b>ВОРК</b>"
    if text.startswith("💰") or text.startswith("<"):
        return text
    return f"💰 <b>ВОРК</b>\n\n{text}"
