from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from bot import texts as default_texts
from bot.content_format import StageContent


@dataclass(frozen=True, slots=True)
class Application:
    user_id: int
    username: str | None
    full_name: str
    source: str
    answers: str
    status: str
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
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL
                )
                """
            )
            cursor = await db.execute("PRAGMA table_info(applications)")
            cols = {row[1] for row in await cursor.fetchall()}
            if "status" not in cols:
                await db.execute(
                    "ALTER TABLE applications ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'"
                )

            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_texts (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    media_type TEXT,
                    media_file_id TEXT
                )
                """
            )
            text_cursor = await db.execute("PRAGMA table_info(bot_texts)")
            text_cols = {row[1] for row in await text_cursor.fetchall()}
            if "media_type" not in text_cols:
                await db.execute("ALTER TABLE bot_texts ADD COLUMN media_type TEXT")
            if "media_file_id" not in text_cols:
                await db.execute("ALTER TABLE bot_texts ADD COLUMN media_file_id TEXT")

            for key, (_title, value) in default_texts.TEXT_KEYS.items():
                await db.execute(
                    "INSERT OR IGNORE INTO bot_texts (key, value) VALUES (?, ?)",
                    (key, value),
                )

            # One-time split: old combined application_form -> intro + form.
            cursor = await db.execute(
                "SELECT value FROM bot_texts WHERE key = 'application_form'"
            )
            row = await cursor.fetchone()
            intro_row = await (
                await db.execute(
                    "SELECT value FROM bot_texts WHERE key = 'application_form_intro'"
                )
            ).fetchone()
            if row and row[0]:
                current = str(row[0])
                marker = "1) Возраст"
                if marker in current and current.strip().startswith(
                    ("заполни", "Заполни", "Запомните", "запомните", "Заполните")
                ):
                    before, _, after = current.partition(marker)
                    intro = before.strip().rstrip(":").strip() or default_texts.APPLICATION_FORM_INTRO
                    form = (marker + after).strip()
                    await db.execute(
                        """
                        INSERT INTO bot_texts (key, value) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value
                        """,
                        ("application_form_intro", intro),
                    )
                    await db.execute(
                        "UPDATE bot_texts SET value = ? WHERE key = 'application_form'",
                        (form,),
                    )
                elif intro_row is None:
                    await db.execute(
                        "INSERT OR IGNORE INTO bot_texts (key, value) VALUES (?, ?)",
                        (
                            "application_form_intro",
                            default_texts.APPLICATION_FORM_INTRO,
                        ),
                    )
            await db.commit()

    async def get_stage(self, key: str) -> StageContent:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT key, value, media_type, media_file_id
                FROM bot_texts
                WHERE key = ?
                """,
                (key,),
            )
            row = await cursor.fetchone()
            if row:
                return StageContent(
                    key=str(row["key"]),
                    text=str(row["value"] or ""),
                    media_type=row["media_type"],
                    media_file_id=row["media_file_id"],
                )
        _title, fallback = default_texts.TEXT_KEYS.get(key, (key, key))
        return StageContent(key=key, text=fallback)

    async def get_text(self, key: str) -> str:
        return (await self.get_stage(key)).text

    async def set_stage(
        self,
        key: str,
        value: str,
        *,
        media_type: str | None = None,
        media_file_id: str | None = None,
        clear_media: bool = False,
    ) -> StageContent:
        async with aiosqlite.connect(self.path) as db:
            if clear_media:
                media_type = None
                media_file_id = None
            await db.execute(
                """
                INSERT INTO bot_texts (key, value, media_type, media_file_id)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    media_type = excluded.media_type,
                    media_file_id = excluded.media_file_id
                """,
                (key, value, media_type, media_file_id),
            )
            await db.commit()
        return await self.get_stage(key)

    async def set_text(self, key: str, value: str) -> None:
        # Text-only save clears previously attached media.
        await self.set_stage(key, value, clear_media=True)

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
            status="pending",
            created_at=created_at,
        )
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO applications (
                    user_id, username, full_name, source, answers, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    application.user_id,
                    application.username,
                    application.full_name,
                    application.source,
                    application.answers,
                    application.status,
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
                SELECT user_id, username, full_name, source, answers, status, created_at
                FROM applications
                WHERE user_id = ?
                """,
                (user_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            return Application(**dict(row))

    async def list_applications(self, status: str | None = None) -> list[Application]:
        query = """
            SELECT user_id, username, full_name, source, answers, status, created_at
            FROM applications
        """
        params: tuple[object, ...] = ()
        if status:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY created_at DESC"

        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [Application(**dict(row)) for row in rows]

    async def set_status(self, user_id: int, status: str) -> Application | None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE applications SET status = ? WHERE user_id = ?",
                (status, user_id),
            )
            await db.commit()
        return await self.get_application(user_id)

    async def delete_application(self, user_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM applications WHERE user_id = ?", (user_id,))
            await db.commit()
