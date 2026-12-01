from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite


@dataclass(frozen=True, slots=True)
class Application:
    user_id: int
    username: str | None
    full_name: str
    source: str
    answers: str
    created_at: str


class ApplicationStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    source TEXT NOT NULL,
                    answers TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.commit()

    async def has_application(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT 1 FROM applications WHERE user_id = ? LIMIT 1",
                (user_id,),
            )
            row = await cursor.fetchone()
            return row is not None

    async def save_application(
        self,
        *,
        user_id: int,
        username: str | None,
        full_name: str,
        source: str,
        answers: str,
    ) -> Application:
        created_at = datetime.now(timezone.utc).isoformat()
        application = Application(
            user_id=user_id,
            username=username,
            full_name=full_name,
            source=source,
            answers=answers,
            created_at=created_at,
        )
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO applications (
                    user_id, username, full_name, source, answers, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    application.user_id,
                    application.username,
                    application.full_name,
                    application.source,
                    application.answers,
                    application.created_at,
                ),
            )
            await db.commit()
        return application

    async def get_application(self, user_id: int) -> Application | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT user_id, username, full_name, source, answers, created_at
                FROM applications
                WHERE user_id = ?
                """,
                (user_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            return Application(**dict(row))
