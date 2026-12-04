from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from workfeed.templates import (
    POST_TEMPLATE,
    TEMPLATE_FORMAT_FIELDS,
    is_legacy_time_template,
    upgrade_time_placeholder,
)


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _norm_user(username: str) -> str:
    name = username.strip()
    if not name.startswith("@"):
        name = "@" + name.lstrip("@")
    return name


@dataclass
class UserDayLimits:
    """Daily profit caps in dollars for one username."""

    min_usd: int = 100
    max_usd: int = 800


@dataclass
class WorkfeedStore:
    """Persistent runtime settings for the separate workfeed bot."""

    path: Path
    interval_min_minutes: int = 40
    interval_max_minutes: int = 90
    default_limits: UserDayLimits = field(default_factory=UserDayLimits)
    user_limits: dict[str, UserDayLimits] = field(default_factory=dict)
    # date -> username -> dollars posted today
    daily_amounts: dict[str, dict[str, int]] = field(default_factory=dict)
    post_template: str = field(default_factory=lambda: POST_TEMPLATE)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def load(
        cls,
        path: Path,
        *,
        interval_min_minutes: int = 40,
        interval_max_minutes: int = 90,
        default_min: int = 100,
        default_max: int = 800,
    ) -> WorkfeedStore:
        store = cls(
            path=path,
            interval_min_minutes=interval_min_minutes,
            interval_max_minutes=interval_max_minutes,
            default_limits=UserDayLimits(default_min, default_max),
        )
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            store.interval_min_minutes = int(
                raw.get("interval_min_minutes", store.interval_min_minutes)
            )
            store.interval_max_minutes = int(
                raw.get("interval_max_minutes", store.interval_max_minutes)
            )
            d = raw.get("default_limits") or {}
            # migrate old post-count keys if present
            store.default_limits = UserDayLimits(
                min_usd=int(
                    d.get("min_usd", d.get("min_rub", d.get("min_posts", default_min)))
                    if "min_usd" in d or "min_posts" not in d
                    else default_min
                ),
                max_usd=int(
                    d.get("max_usd", d.get("max_rub", d.get("max_posts", default_max)))
                    if "max_usd" in d or "max_posts" not in d
                    else default_max
                ),
            )
            # If only old post counts existed (tiny numbers), reset to USD defaults.
            if store.default_limits.max_usd <= 50 or store.default_limits.max_usd >= 2000:
                store.default_limits = UserDayLimits(default_min, default_max)

            user_limits: dict[str, UserDayLimits] = {}
            for k, v in (raw.get("user_limits") or {}).items():
                lim = UserDayLimits(
                    min_usd=int(v.get("min_usd", v.get("min_rub", v.get("min_posts", default_min)))),
                    max_usd=int(v.get("max_usd", v.get("max_rub", v.get("max_posts", default_max)))),
                )
                if lim.max_usd <= 50 or lim.max_usd >= 2000:
                    lim = UserDayLimits(default_min, default_max)
                user_limits[_norm_user(k)] = lim
            store.user_limits = user_limits

            amounts = raw.get("daily_amounts") or {}
            # drop obsolete daily_counts from old version
            store.daily_amounts = {
                str(day): {_norm_user(u): int(c) for u, c in users.items()}
                for day, users in amounts.items()
            }
            tmpl = str(raw.get("post_template") or "").strip()
            if tmpl and not is_legacy_time_template(tmpl):
                store.post_template = upgrade_time_placeholder(tmpl)
            else:
                # Drop stock «Время» default in favour of 70/30 curator split.
                store.post_template = POST_TEMPLATE
        store._normalize_interval()
        store._normalize_limits(store.default_limits)
        for lim in store.user_limits.values():
            store._normalize_limits(lim)
        store.save()
        return store

    def _normalize_interval(self) -> None:
        self.interval_min_minutes = max(1, int(self.interval_min_minutes))
        self.interval_max_minutes = max(1, int(self.interval_max_minutes))
        if self.interval_max_minutes < self.interval_min_minutes:
            self.interval_min_minutes, self.interval_max_minutes = (
                self.interval_max_minutes,
                self.interval_min_minutes,
            )

    def _normalize_limits(self, limits: UserDayLimits) -> None:
        limits.min_usd = max(0, int(limits.min_usd))
        limits.max_usd = max(0, int(limits.max_usd))
        if limits.max_usd < limits.min_usd:
            limits.min_usd, limits.max_usd = limits.max_usd, limits.min_usd

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "interval_min_minutes": self.interval_min_minutes,
                "interval_max_minutes": self.interval_max_minutes,
                "default_limits": asdict(self.default_limits),
                "user_limits": {k: asdict(v) for k, v in self.user_limits.items()},
                "daily_amounts": self.daily_amounts,
                "post_template": self.post_template,
            }
            self.path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    def set_interval(self, min_minutes: int, max_minutes: int) -> None:
        self.interval_min_minutes = min_minutes
        self.interval_max_minutes = max_minutes
        self._normalize_interval()
        self.save()

    def set_default_limits(self, min_usd: int, max_usd: int) -> None:
        self.default_limits = UserDayLimits(min_usd, max_usd)
        self._normalize_limits(self.default_limits)
        self.save()

    def set_user_limits(self, username: str, min_usd: int, max_usd: int) -> None:
        key = _norm_user(username)
        limits = UserDayLimits(min_usd, max_usd)
        self._normalize_limits(limits)
        self.user_limits[key] = limits
        self.save()

    def set_post_template(self, template: str) -> None:
        text = (template or "").strip()
        if not text:
            raise ValueError("Шаблон пустой")
        # Must be able to format with the four fields.
        try:
            text.format(**{name: "x" for name in TEMPLATE_FORMAT_FIELDS})
        except Exception as exc:  # noqa: BLE001
            raise ValueError(
                "Плейсхолдеры: {username}, {direction}, {amount}, "
                "{worker_percent}, {curator_percent}, {worker_amount}, "
                "{curator_amount}, {curator} (и устар. {time}). "
                f"Ошибка: {exc}"
            ) from exc
        self.post_template = text
        self.save()

    def limits_for(self, username: str) -> UserDayLimits:
        return self.user_limits.get(_norm_user(username), self.default_limits)

    def _prune_old_days(self) -> None:
        today = _today()
        self.daily_amounts = {today: self.daily_amounts.get(today, {})}

    def amount_today(self, username: str) -> int:
        self._prune_old_days()
        return int(self.daily_amounts.get(_today(), {}).get(_norm_user(username), 0))

    def record_amount(self, username: str, amount_usd: int) -> int:
        self._prune_old_days()
        today = _today()
        day = self.daily_amounts.setdefault(today, {})
        key = _norm_user(username)
        day[key] = int(day.get(key, 0)) + int(amount_usd)
        self.save()
        return day[key]

    def room_today(self, username: str) -> int:
        limits = self.limits_for(username)
        return max(0, limits.max_usd - self.amount_today(username))

    def eligible_usernames(
        self,
        pool: tuple[str, ...] | list[str],
        *,
        min_amount: int,
    ) -> list[str]:
        """Users with enough room for at least min_amount. Prefer under daily min $."""
        self._prune_old_days()
        under_min: list[str] = []
        under_max: list[str] = []
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            current = self.amount_today(user)
            room = limits.max_usd - current
            if room < min_amount:
                continue
            if current < limits.min_usd:
                under_min.append(user)
            under_max.append(user)
        return under_min or under_max

    def status_text(self, pool: tuple[str, ...] | list[str]) -> str:
        self._prune_old_days()
        lines = [
            f"⏱ Интервал: {self.interval_min_minutes}–{self.interval_max_minutes} мин",
            f"📊 Лимиты по умолчанию: {self.default_limits.min_usd}–"
            f"{self.default_limits.max_usd} $/день",
            "",
            "Сегодня по юзернеймам ($):",
        ]
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            current = self.amount_today(user)
            mark = "✓" if current >= limits.min_usd else "·"
            lines.append(
                f"{mark} {user}: ${current} "
                f"(мин {limits.min_usd} / макс {limits.max_usd})"
            )
        return "\n".join(lines)
