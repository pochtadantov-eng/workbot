"""Fixed post template — only username / direction / amount / time change."""

from __future__ import annotations

import os
import random
from datetime import datetime, timezone

WELCOME = (
    "📢 <b>Отдельный бот ворк-ленты</b>\n"
    "\n"
    "Постит в канал <code>{channel}</code> одинаковые посты по шаблону.\n"
    "Меняются только: юзернейм, направление, сумма, время.\n"
    "\n"
    "Авто: <b>{auto}</b> · интервал <b>{min_m}–{max_m} мин</b>\n"
    "\n"
    "⏱ Интервал — пауза между постами\n"
    "📊 Лимиты — мин/макс $ в день на юзернейм\n"
    "📝 Шаблон поста — текст сообщения о ворке\n"
    "🎲 Пост сейчас · ⏸/▶️ авто"
)

POST_TEMPLATE = (
    "💰 <b>ВОРК</b>\n"
    "\n"
    "👤 Воркер: {username}\n"
    "📂 Направление: <b>{direction}</b>\n"
    "💵 Сумма: <b>$ {amount}</b>\n"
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

# Profit amounts in USD shown in channel posts.
AMOUNT_CHOICES = (
    45, 60, 75, 90, 110, 130, 150, 180, 200, 240,
    280, 320, 380, 420, 500, 560, 640, 720, 850,
)


def _split_csv(raw: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in raw.split(",") if part.strip())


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
    del now  # reserved for tests / future local TZ
    mode = random.choice(("clock", "ago_min", "ago_hour"))
    if mode == "clock":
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
    usernames: tuple[str, ...] | list[str] | None = None,
    directions: tuple[str, ...] | None = None,
    username: str | None = None,
    amount: int | None = None,
    now: datetime | None = None,
) -> dict[str, str]:
    users = list(usernames) if usernames is not None else list(load_usernames())
    if not users:
        users = list(DEFAULT_USERNAMES)
    dirs = directions or load_directions()
    chosen = username or random.choice(users)
    if not chosen.startswith("@"):
        chosen = "@" + chosen.lstrip("@")
    value = amount if amount is not None else random.choice(AMOUNT_CHOICES)
    return {
        "username": chosen,
        "direction": random.choice(dirs),
        "amount": f"{int(value):,}".replace(",", " "),
        "amount_int": str(int(value)),
        "time": _random_time_label(now),
    }


def render_random_post(
    *,
    usernames: tuple[str, ...] | list[str] | None = None,
    directions: tuple[str, ...] | None = None,
    username: str | None = None,
    amount: int | None = None,
    now: datetime | None = None,
    template: str | None = None,
) -> tuple[str, int]:
    fields = random_work_fields(
        usernames=usernames,
        directions=directions,
        username=username,
        amount=amount,
        now=now,
    )
    amount_int = int(fields.pop("amount_int"))
    tmpl = template or os.getenv("WORKFEED_POST_TEMPLATE", "").strip() or POST_TEMPLATE
    try:
        body = tmpl.format(**fields)
    except KeyError:
        body = POST_TEMPLATE.format(**fields)
    return body, amount_int
