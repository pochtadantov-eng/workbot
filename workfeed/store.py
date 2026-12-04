from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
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
    min_posts: int = 1
    max_posts: int = 3


@dataclass
class WorkfeedStore:
    """Persistent runtime settings for the separate workfeed bot."""

    path: Path
    interval_min_minutes: int = 40
    interval_max_minutes: int = 90
    default_limits: UserDayLimits = field(default_factory=UserDayLimits)
    # per-username overrides
    user_limits: dict[str, UserDayLimits] = field(default_factory=dict)
    # date -> username -> count
    daily_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def load(
        cls,
        path: Path,
        *,
        interval_min_minutes: int = 40,
        interval_max_minutes: int = 90,
        default_min: int = 1,
        default_max: int = 3,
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
            store.default_limits = UserDayLimits(
                min_posts=int(d.get("min_posts", default_min)),
                max_posts=int(d.get("max_posts", default_max)),
            )
            store.user_limits = {
                _norm_user(k): UserDayLimits(
                    min_posts=int(v.get("min_posts", default_min)),
                    max_posts=int(v.get("max_posts", default_max)),
                )
                for k, v in (raw.get("user_limits") or {}).items()
            }
            store.daily_counts = {
                str(day): { _norm_user(u): int(c) for u, c in users.items() }
                for day, users in (raw.get("daily_counts") or {}).items()
            }
        store._normalize_interval()
        store._normalize_limits(store.default_limits)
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
        limits.min_posts = max(0, int(limits.min_posts))
        limits.max_posts = max(0, int(limits.max_posts))
        if limits.max_posts < limits.min_posts:
            limits.min_posts, limits.max_posts = limits.max_posts, limits.min_posts

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "interval_min_minutes": self.interval_min_minutes,
                "interval_max_minutes": self.interval_max_minutes,
                "default_limits": asdict(self.default_limits),
                "user_limits": {k: asdict(v) for k, v in self.user_limits.items()},
                "daily_counts": self.daily_counts,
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

    def set_default_limits(self, min_posts: int, max_posts: int) -> None:
        self.default_limits = UserDayLimits(min_posts, max_posts)
        self._normalize_limits(self.default_limits)
        self.save()

    def set_user_limits(self, username: str, min_posts: int, max_posts: int) -> None:
        key = _norm_user(username)
        limits = UserDayLimits(min_posts, max_posts)
        self._normalize_limits(limits)
        self.user_limits[key] = limits
        self.save()

    def limits_for(self, username: str) -> UserDayLimits:
        key = _norm_user(username)
        return self.user_limits.get(key, self.default_limits)

    def _prune_old_days(self) -> None:
        today = _today()
        # keep today only
        self.daily_counts = {today: self.daily_counts.get(today, {})}

    def count_today(self, username: str) -> int:
        self._prune_old_days()
        return int(self.daily_counts.get(_today(), {}).get(_norm_user(username), 0))

    def record_post(self, username: str) -> int:
        self._prune_old_days()
        today = _today()
        day = self.daily_counts.setdefault(today, {})
        key = _norm_user(username)
        day[key] = int(day.get(key, 0)) + 1
        self.save()
        return day[key]

    def eligible_usernames(self, pool: tuple[str, ...] | list[str]) -> list[str]:
        """Users still under daily max. Prefer those below daily min."""
        self._prune_old_days()
        under_min: list[str] = []
        under_max: list[str] = []
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            count = self.count_today(user)
            if count >= limits.max_posts:
                continue
            if count < limits.min_posts:
                under_min.append(user)
            under_max.append(user)
        return under_min or under_max

    def status_text(self, pool: tuple[str, ...] | list[str]) -> str:
        self._prune_old_days()
        lines = [
            f"⏱ Интервал: {self.interval_min_minutes}–{self.interval_max_minutes} мин",
            f"📊 Лимиты по умолчанию: {self.default_limits.min_posts}–"
            f"{self.default_limits.max_posts} профитов/день",
            "",
            "Сегодня по юзернеймам:",
        ]
        for raw in pool:
            user = _norm_user(raw)
            limits = self.limits_for(user)
            count = self.count_today(user)
            mark = "✓" if count >= limits.min_posts else "·"
            lines.append(
                f"{mark} {user}: {count} "
                f"(мин {limits.min_posts} / макс {limits.max_posts})"
            )
        return "\n".join(lines)
