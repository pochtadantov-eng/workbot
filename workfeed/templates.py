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
    "💎/👥 Суммы — размер одного поста (VIP огромные / воркеры маленькие)\n"
    "💎/📊 День — лимит $/день отдельно для VIP и воркеров\n"
    "📝 Шаблон поста — текст сообщения о ворке\n"
    "🎲 Пост сейчас · ⏸/▶️ авто"
)

# Everyone: worker 70% / curator 30%.
WORKER_PERCENT = 70
CURATOR_PERCENT = 30
DEFAULT_CURATOR = "@Taynodaro"

# Filled at render-time: either «Воркер 63💵 / Куратор 27💵» or just «90💵».
PROFIT_PLACEHOLDER = "{profit}"

# Premium custom emoji IDs from the GREEN PROJECT pack (fallback glyphs for non‑Premium).
PREMIUM_MONEY = '<tg-emoji emoji-id="5787632176988165361">💰</tg-emoji>'
PREMIUM_USER = '<tg-emoji emoji-id="6032994772321309200">👤</tg-emoji>'
PREMIUM_DOLLAR = '<tg-emoji emoji-id="5409048419211682843">💵</tg-emoji>'
PREMIUM_LIKE = '<tg-emoji emoji-id="5766933926429854499">👍</tg-emoji>'

POST_TEMPLATE = (
    f"{PREMIUM_MONEY} ВОРК\n"
    "\n"
    f"{PREMIUM_USER} Воркер: {{username}}\n"
    "┠ Направление: {direction}\n"
    f"┠ Сумма: {{amount}}{PREMIUM_DOLLAR}\n"
    f"┠ Профит: {PROFIT_PLACEHOLDER}\n"
    f"Комьюнити: GREEN PROJECT {PREMIUM_LIKE}"
)

# Old defaults — upgrade stored copies on load.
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

PLAIN_POST_TEMPLATE = (
    "💰 <b>ВОРК</b>\n"
    "\n"
    "👤 Воркер: {username}\n"
    "📂 Направление: <b>{direction}</b>\n"
    "💵 Сумма: <b>$ {amount}</b>\n"
    "💸 Профит: {profit}\n"
    "🧑‍🏫 Куратор: {curator}\n"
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
    "@pavlik_chernovorec",
    "@danuton",
    "@Claps555",
)

# These get the full top-up sum in «Профит», without 70/30 curator cut.
DEFAULT_NO_SPLIT_USERNAMES = (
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
    "profit",
)


def _split_csv(raw: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in raw.split(",") if part.strip())


def _fmt_money(value: int) -> str:
    return f"{int(value):,}".replace(",", " ")


def _norm_username(username: str) -> str:
    name = (username or "").strip()
    if not name.startswith("@"):
        name = "@" + name.lstrip("@")
    return name


def load_usernames() -> tuple[str, ...]:
    raw = os.getenv("WORKFEED_USERNAMES", "").strip()
    if raw:
        names = [_norm_username(item) for item in _split_csv(raw)]
        return tuple(names) or DEFAULT_USERNAMES
    return DEFAULT_USERNAMES


def load_directions() -> tuple[str, ...]:
    raw = os.getenv("WORKFEED_DIRECTIONS", "").strip()
    if raw:
        return _split_csv(raw) or DEFAULT_DIRECTIONS
    return DEFAULT_DIRECTIONS


def load_curator() -> str:
    raw = os.getenv("WORKFEED_CURATOR", "").strip() or DEFAULT_CURATOR
    return _norm_username(raw)


def load_no_split_usernames() -> frozenset[str]:
    """Owner + curator (and optional env list) — full sum, no curator cut."""
    names = {_norm_username(u).casefold() for u in DEFAULT_NO_SPLIT_USERNAMES}
    names.add(load_curator().casefold())
    raw = os.getenv("WORKFEED_NO_SPLIT_USERNAMES", "").strip()
    for item in _split_csv(raw):
        names.add(_norm_username(item).casefold())
    return frozenset(names)


def skips_curator_split(username: str) -> bool:
    return _norm_username(username).casefold() in load_no_split_usernames()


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


def format_profit(
    total: int,
    *,
    username: str,
    dollar: str | None = None,
) -> tuple[str, int, int, int, int]:
    """Build profit text + split numbers. No-split users get the full top-up only."""
    mark = PREMIUM_DOLLAR if dollar is None else dollar
    total_i = int(total)
    if skips_curator_split(username):
        return f"{total_i}{mark}", 100, 0, total_i, 0
    wp, cp, worker_usd, curator_usd = split_profit(total_i, load_worker_percent())
    text = f"Воркер {worker_usd}{mark} / Куратор {curator_usd}{mark}"
    return text, wp, cp, worker_usd, curator_usd


def is_legacy_time_template(template: str) -> bool:
    """Stock templates without premium emoji — restore the premium default."""
    text = (template or "").strip()
    if not text:
        return True
    if text in {LEGACY_POST_TEMPLATE.strip(), PLAIN_POST_TEMPLATE.strip()}:
        return True
    # Old stock posts that fell back to plain Unicode emoji (no <tg-emoji>).
    if (
        "tg-emoji" not in text
        and "ВОРК" in text
        and "{username}" in text
        and (text.startswith("💰") or "💰 <b>ВОРК</b>" in text)
    ):
        return True
    return False


def _branch_profit_block() -> str:
    return f"┠ Профит: {PROFIT_PLACEHOLDER}"


def normalize_profit_line(template: str) -> str:
    """Use {{profit}} so no-split users can show a flat top-up sum."""
    text = template or ""
    if "{profit}" in text:
        return text
    desired = _branch_profit_block()
    patterns = (
        # Current live / short split with optional premium-dollar emoji after amounts.
        r"┠ Профит:\s*Воркер\s*\{worker_amount\}(?:\$|<tg-emoji[^>]*>[^<]*</tg-emoji>)?\s*/\s*"
        r"Куратор\s*\{curator_amount\}(?:\$|<tg-emoji[^>]*>[^<]*</tg-emoji>)?"
        r"(?:\n┠ Куратор: \{curator\})?",
        r"💸 Профит:\s*Воркер\s*\{worker_amount\}\$\s*/\s*Куратор\s*\{curator_amount\}\$"
        r"(?:\n🧑‍🏫 Куратор: \{curator\})?",
        r"Профит:\s*Воркер\s*\{worker_amount\}\$\s*/\s*Куратор\s*\{curator_amount\}\$",
        r"┠ Профит: тебе \{worker_percent\}% \(\$ \{worker_amount\}\) · "
        r"куратор \{curator_percent\}% \(\$ \{curator_amount\}\)"
        r"(?:\n┠ Куратор: \{curator\})?",
        r"💸 Профит: тебе <b>\{worker_percent\}%</b> \(\$ \{worker_amount\}\) · "
        r"куратор <b>\{curator_percent\}%</b> \(\$ \{curator_amount\}\)",
    )
    for pattern in patterns:
        if re.search(pattern, text):
            return re.sub(pattern, desired, text, count=1)
    return text


def upgrade_time_placeholder(template: str) -> str:
    """Replace a dedicated time line with the profit placeholder."""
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
    if re.search(r"(?m)^[ \t]*\{time\}[ \t]*$", text):
        return re.sub(r"(?m)^[ \t]*\{time\}[ \t]*$", profit_line, text, count=1)
    return text


def flatten_rendered_profit(text: str, *, amount: int, username: str) -> str:
    """Fallback: collapse an already-rendered split line for no-split users."""
    if not skips_curator_split(username):
        return text
    pattern = (
        r"(Профит:\s*)Воркер\s+\d+"
        r"((?:\s*<tg-emoji[^>]*>[^<]*</tg-emoji>|\s*\$)?)"
        r"\s*/\s*Куратор\s+\d+"
        r"(?:\s*<tg-emoji[^>]*>[^<]*</tg-emoji>|\s*\$)?"
    )

    def _repl(match: re.Match[str]) -> str:
        suffix = match.group(2) or "$"
        if not suffix.strip():
            suffix = "$"
        return f"{match.group(1)}{int(amount)}{suffix}"

    return re.sub(pattern, _repl, text, count=1)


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
    profit, wp, cp, worker_usd, curator_usd = format_profit(
        int(value), username=chosen
    )
    return {
        "username": chosen,
        "direction": random.choice(dirs),
        "amount": _fmt_money(int(value)),
        "amount_int": str(int(value)),
        # kept so старые шаблоны с {time} не падают
        "time": profit,
        "curator": load_curator(),
        "worker_percent": str(wp),
        "curator_percent": str(cp),
        "worker_amount": str(worker_usd),
        "curator_amount": str(curator_usd),
        "profit": profit,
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
    chosen = fields["username"]
    tmpl = template or os.getenv("WORKFEED_POST_TEMPLATE", "").strip() or POST_TEMPLATE
    try:
        body = tmpl.format(**fields)
    except KeyError:
        body = POST_TEMPLATE.format(**fields)
    body = flatten_rendered_profit(body, amount=amount_int, username=chosen)
    return body, amount_int
