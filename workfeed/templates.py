"""Fixed post template — username / direction / amount / profit split change."""

from __future__ import annotations

import os
import random
import re
from datetime import datetime

WELCOME = (
    "📢 <b>Отдельный бот ворк-ленты</b>\n"
    "\n"
    "Постит в канал <code>{channel}</code> одинаковые посты по шаблону.\n"
    "Меняются: юзернейм, направление, сумма, доли профита.\n"
    "\n"
    "Авто: <b>{auto}</b> · интервал <b>{min_m}–{max_m} мин</b>\n"
    "\n"
    "⏱ Интервал — пауза между постами\n"
    "📊 Лимиты — мин/макс $ в день на юзернейм\n"
    "📝 Шаблон поста — текст сообщения о ворке\n"
    "🎲 Пост сейчас · ⏸/▶️ авто"
)

# Everyone: worker 70% / curator 30%.
WORKER_PERCENT = 70
CURATOR_PERCENT = 30
DEFAULT_CURATOR = "@Taynodaro"

PROFIT_LINE = "Профит: Воркер {worker_amount}$ / Куратор {curator_amount}$"

POST_TEMPLATE = (
    "💰 <b>ВОРК</b>\n"
    "\n"
    "👤 Воркер: {username}\n"
    "📂 Направление: <b>{direction}</b>\n"
    "💵 Сумма: <b>$ {amount}</b>\n"
    f"💸 {PROFIT_LINE}\n"
    "🧑‍🏫 Куратор: {curator}\n"
    "\n"
    "GREEN PROJECT"
)

# Old default — upgrade stored copies on load.
LEGACY_POST_TEMPLATE = (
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

TEMPLATE_FORMAT_FIELDS = (
    "username",
    "direction",
    "amount",
    "time",
    "curator",
    "worker_percent",
    "curator_percent",
    "worker_amount",
    "curator_amount",
)


def _split_csv(raw: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in raw.split(",") if part.strip())


def _fmt_money(value: int) -> str:
    return f"{int(value):,}".replace(",", " ")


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


def load_curator() -> str:
    raw = os.getenv("WORKFEED_CURATOR", "").strip() or DEFAULT_CURATOR
    if not raw.startswith("@"):
        raw = "@" + raw.lstrip("@")
    return raw


def load_worker_percent() -> int:
    raw = os.getenv("WORKFEED_WORKER_PERCENT", "").strip()
    if not raw:
        return WORKER_PERCENT
    value = int(raw)
    return max(0, min(100, value))


def split_profit(total: int, worker_percent: int | None = None) -> tuple[int, int, int, int]:
    """Return worker_pct, curator_pct, worker_usd, curator_usd."""
    wp = WORKER_PERCENT if worker_percent is None else max(0, min(100, int(worker_percent)))
    cp = 100 - wp
    worker_usd = int(round(int(total) * wp / 100))
    curator_usd = int(total) - worker_usd
    return wp, cp, worker_usd, curator_usd


def is_legacy_time_template(template: str) -> bool:
    """Only the stock default with «Время» — never wipe a custom premium template."""
    text = (template or "").strip()
    return bool(text) and text == LEGACY_POST_TEMPLATE.strip()


def _branch_profit_block() -> str:
    return f"┠ {PROFIT_LINE}\n┠ Куратор: {{curator}}"


def normalize_profit_line(template: str) -> str:
    """Force the channel profit line to «Воркер X$ / Куратор Y$» (70/30)."""
    text = template or ""
    desired = _branch_profit_block()
    # Old verbose split line (with or without tree prefix).
    patterns = (
        r"┠ Профит: тебе \{worker_percent\}% \(\$ \{worker_amount\}\) · "
        r"куратор \{curator_percent\}% \(\$ \{curator_amount\}\)"
        r"(?:\n┠ Куратор: \{curator\})?",
        r"💸 Профит: тебе <b>\{worker_percent\}%</b> \(\$ \{worker_amount\}\) · "
        r"куратор <b>\{curator_percent\}%</b> \(\$ \{curator_amount\}\)",
        r"Профит: тебе \{worker_percent\}% \(\$ \{worker_amount\}\) · "
        r"куратор \{curator_percent\}% \(\$ \{curator_amount\}\)"
        r"(?:\n(?:🧑‍🏫 |┠ )?Куратор: \{curator\})?",
    )
    for pattern in patterns:
        if re.search(pattern, text):
            return re.sub(pattern, desired, text, count=1)
    # Already short form but wrong wording / missing $ placement.
    short = (
        r"┠ Профит:.*\{worker_amount\}.*\{curator_amount\}.*"
        r"(?:\n┠ Куратор: \{curator\})?"
    )
    if re.search(short, text) and "Воркер {worker_amount}$ / Куратор {curator_amount}$" not in text:
        return re.sub(short, desired, text, count=1)
    return text


def upgrade_time_placeholder(template: str) -> str:
    """Replace a dedicated time line with explicit 70/30 curator split."""
    text = normalize_profit_line(template or "")
    if "{time}" not in text:
        return text
    profit_line = _branch_profit_block()
    for old in (
        "🕐 Время: {time}",
        "Время: {time}",
        "┠ {time}",
        "├ {time}",
    ):
        if old in text:
            return text.replace(old, profit_line, 1)
    # Whole line is only {time}
    if re.search(r"(?m)^[ \t]*\{time\}[ \t]*$", text):
        return re.sub(r"(?m)^[ \t]*\{time\}[ \t]*$", profit_line, text, count=1)
    return text


def random_work_fields(
    *,
    usernames: tuple[str, ...] | list[str] | None = None,
    directions: tuple[str, ...] | None = None,
    username: str | None = None,
    amount: int | None = None,
    now: datetime | None = None,
) -> dict[str, str]:
    del now  # kept for call-site compatibility
    users = list(usernames) if usernames is not None else list(load_usernames())
    if not users:
        users = list(DEFAULT_USERNAMES)
    dirs = directions or load_directions()
    chosen = username or random.choice(users)
    if not chosen.startswith("@"):
        chosen = "@" + chosen.lstrip("@")
    value = amount if amount is not None else random.choice(AMOUNT_CHOICES)
    wp, cp, worker_usd, curator_usd = split_profit(int(value), load_worker_percent())
    return {
        "username": chosen,
        "direction": random.choice(dirs),
        "amount": _fmt_money(int(value)),
        "amount_int": str(int(value)),
        # kept so старые шаблоны с {time} не падают — вместо «N мин назад»
        "time": f"{wp}% / куратор {cp}%",
        "curator": load_curator(),
        "worker_percent": str(wp),
        "curator_percent": str(cp),
        # Plain ints so the line reads «Воркер 63$ / Куратор 27$».
        "worker_amount": str(worker_usd),
        "curator_amount": str(curator_usd),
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
