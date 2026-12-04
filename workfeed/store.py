from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _norm_user(username: str) -> str:
    name = username.strip()
    if not name.startswith("@"):
        name = "@" + name.lstrip("@")
    return name


@dataclass
class UserDayLimits:
    """Daily profit caps in rubles for one username."""

    min_rub: int = 5_000
    max_rub: int = 40_000


@dataclass
class WorkfeedStore:
    """Persistent runtime settings for the separate workfeed bot."""

    path: Path
    interval_min_minutes: int = 40
    interval_max_minutes: int = 90
    default_limits: UserDayLimits = field(default_factory=UserDayLimits)
    user_limits: dict[str, UserDayLimits] = field(default_factory=dict)
    # date -> username -> rubles posted today
    daily_amounts: dict[str, dict[str, int]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def load(
        cls,
        path: Path,
        *,
        interval_min_minutes: int = 40,
        interval_max_minutes: int = 90,
        default_min: int = 5_000,
        default_max: int = 40_000,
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
                min_rub=int(
                    d.get("min_rub", d.get("min_posts", default_min))
                    if "min_rub" in d or "min_posts" not in d
                    else default_min
                ),
                max_rub=int(
                    d.get("max_rub", d.get("max_posts", default_max))
                    if "max_rub" in d or "max_posts" not in d
                    else default_max
                ),
            )
            # If only old post counts existed (tiny numbers), reset to rub defaults.
            if store.default_limits.max_rub <= 50:
                store.default_limits = UserDayLimits(default_min, default_max)

            user_limits: dict[str, UserDayLimits] = {}
            for k, v in (raw.get("user_limits") or {}).items():
                lim = UserDayLimits(
                    min_rub=int(v.get("min_rub", v.get("min_posts", default_min))),
                    max_rub=int(v.get("max_rub", v.get("max_posts", default_max))),
                )
                if lim.max_rub <= 50:
                    lim = UserDayLimits(default_min, default_max)
                user_limits[_norm_user(k)] = lim
            store.user_limits = user_limits

            amounts = raw.get("daily_amounts") or {}
            # drop obsolete daily_counts from old version
            store.daily_amounts = {
                str(day): {_norm_user(u): int(c) for u, c in users.items()}
                for day, users in amounts.items()
            }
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
        limits.min_rub = max(0, int(limits.min_rub))
        limits.max_rub = max(0, int(limits.max_rub))
        if limits.max_rub < limits.min_rub:
            limits.min_rub, limits.max_rub = limits.max_rub, limits.min_rub

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "interval_min_minutes": self.interval_min_minutes,
                "interval_max_minutes": self.interval_max_minutes,
                "default_limits": asdict(self.default_limits),
                "user_limits": {k: asdict(v) for k, v in self.user_limits.items()},
                "daily_amounts": self.daily_amounts,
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

    def set_default_limits(self, min_rub: int, max_rub: int) -> None:
        self.default_limits = UserDayLimits(min_rub, max_rub)
        self._normalize_limits(self.default_limits)
        self.save()

    def set_user_limits(self, username: str, min_rub: int, max_rub: int) -> None:
        key = _norm_user(username)
        limits = UserDayLimits(min_rub, max_rub)
        self._normalize_limits(limits)
        self.user_limits[key] = limits
        self.save()

    def limits_for(self, username: str) -> UserDayLimits:
        return self.user_limits.get(_norm_user(username), self.default_limits)

    def _prune_old_days(self) -> None:
        today = _today()
        self.daily_amounts = {today: self.daily_amounts.get(today, {})}

    def amount_today(self, username: str) -> int:
        self._prune_old_days()
        return int(self.daily_amounts.get(_today(), {}).get(_norm_user(username), 0))

    def record_amount(self, username: str, amount_rub: int) -> int:
        self._prune_old_days()
        today = _today()
        day = self.daily_amounts.setdefault(today, {})
        key = _norm_user(username)
        day[key] = int(day.get(key, 0)) + int(amount_rub)
        self.save()
        return day[key]

    def room_today(self, username: str) -> int:
        limits = self.limits_for(username)
        return max(0, limits.max_rub - self.amount_today(username))

    def eligible_usernames(
        self,
        pool: tuple[str, ...] | list[str],
        *,
        min_amount: int,
    ) -> list[str]:
        """Users with enough room for at least min_amount. Prefer under daily min ₽."""
        self._prune_old_days()
        under_min: list[str] = []
        under_max: list[str] = []
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            current = self.amount_today(user)
            room = limits.max_rub - current
            if room < min_amount:
                continue
            if current < limits.min_rub:
                under_min.append(user)
            under_max.append(user)
        return under_min or under_max

    def status_text(self, pool: tuple[str, ...] | list[str]) -> str:
        self._prune_old_days()
        lines = [
            f"⏱ Интервал: {self.interval_min_minutes}–{self.interval_max_minutes} мин",
            f"📊 Лимиты по умолчанию: {self.default_limits.min_rub}–"
            f"{self.default_limits.max_rub} ₽/день",
            "",
            "Сегодня по юзернеймам (₽):",
        ]
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            current = self.amount_today(user)
            mark = "✓" if current >= limits.min_rub else "·"
            lines.append(
                f"{mark} {user}: {current} ₽ "
                f"(мин {limits.min_rub} / макс {limits.max_rub})"
            )
        return "\n".join(lines)
