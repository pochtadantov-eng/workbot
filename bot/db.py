from __future__ import annotations

import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from bot import texts as default_texts
from bot.content_format import StageContent
from bot.member_texts import DEFAULT_LINKS


@dataclass(frozen=True, slots=True)
class Application:
    user_id: int
    username: str | None
    full_name: str
    source: str
    answers: str
    status: str
    created_at: str


@dataclass(frozen=True, slots=True)
class Member:
    user_id: int
    nickname: str
    joined_at: str
    earned: float
    percent: float
    ref_code: str


@dataclass(frozen=True, slots=True)
class TopUp:
    id: int
    user_id: int
    title: str
    amount: float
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

            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_stage_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stage_key TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    value TEXT NOT NULL DEFAULT '',
                    media_type TEXT,
                    media_file_id TEXT,
                    delay_after_sec INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            stage_cols = {
                row[1]
                for row in await (
                    await db.execute("PRAGMA table_info(bot_stage_messages)")
                ).fetchall()
            }
            if "delay_after_sec" not in stage_cols:
                await db.execute(
                    "ALTER TABLE bot_stage_messages ADD COLUMN delay_after_sec INTEGER NOT NULL DEFAULT 0"
                )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_stage_messages_key_pos
                ON bot_stage_messages (stage_key, position)
                """
            )

            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS members (
                    user_id INTEGER PRIMARY KEY,
                    nickname TEXT NOT NULL,
                    joined_at TEXT NOT NULL,
                    earned REAL NOT NULL DEFAULT 0,
                    percent REAL NOT NULL DEFAULT 70,
                    ref_code TEXT NOT NULL UNIQUE
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS member_topups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    amount REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES members(user_id)
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_member_topups_user
                ON member_topups (user_id, id DESC)
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_links (
                    key TEXT PRIMARY KEY,
                    url TEXT NOT NULL
                )
                """
            )
            for link_key, link_url in DEFAULT_LINKS.items():
                await db.execute(
                    "INSERT OR IGNORE INTO bot_links (key, url) VALUES (?, ?)",
                    (link_key, link_url),
                )

            for key, (_title, value) in default_texts.TEXT_KEYS.items():
                await db.execute(
                    "INSERT OR IGNORE INTO bot_texts (key, value) VALUES (?, ?)",
                    (key, value),
                )

            # Merge legacy intro into application_form if still present.
            intro_row = await (
                await db.execute(
                    "SELECT value FROM bot_texts WHERE key = 'application_form_intro'"
                )
            ).fetchone()
            form_row = await (
                await db.execute(
                    "SELECT value FROM bot_texts WHERE key = 'application_form'"
                )
            ).fetchone()
            if intro_row and intro_row[0]:
                intro = str(intro_row[0]).strip()
                form = str(form_row[0]).strip() if form_row and form_row[0] else ""
                if intro and intro not in form:
                    merged = f"{intro}\n\n{form}".strip() if form else intro
                    await db.execute(
                        "UPDATE bot_texts SET value = ? WHERE key = 'application_form'",
                        (merged,),
                    )
                await db.execute(
                    "DELETE FROM bot_texts WHERE key = 'application_form_intro'"
                )

            # Migrate single bot_texts rows into ordered stage messages once.
            for key, (_title, default_value) in default_texts.TEXT_KEYS.items():
                existing = await (
                    await db.execute(
                        "SELECT COUNT(1) FROM bot_stage_messages WHERE stage_key = ?",
                        (key,),
                    )
                ).fetchone()
                if existing and int(existing[0]) > 0:
                    continue
                legacy = await (
                    await db.execute(
                        """
                        SELECT value, media_type, media_file_id
                        FROM bot_texts
                        WHERE key = ?
                        """,
                        (key,),
                    )
                ).fetchone()
                value = str(legacy[0]) if legacy and legacy[0] is not None else default_value
                media_type = legacy[1] if legacy else None
                media_file_id = legacy[2] if legacy else None
                await db.execute(
                    """
                    INSERT INTO bot_stage_messages (
                        stage_key, position, value, media_type, media_file_id, delay_after_sec
                    ) VALUES (?, 0, ?, ?, ?, 0)
                    """,
                    (key, value, media_type, media_file_id),
                )

            # Normalize profile caption to placeholders (keep media file_id).
            profile_rows = await (
                await db.execute(
                    """
                    SELECT id, value, media_type, media_file_id FROM bot_stage_messages
                    WHERE stage_key = 'profile'
                    ORDER BY position ASC, id ASC
                    """
                )
            ).fetchall()
            if profile_rows:
                first_id = int(profile_rows[0][0])
                first_value = str(profile_rows[0][1] or "")
                media_type = profile_rows[0][2]
                media_file_id = profile_rows[0][3]
                needs_reset = (
                    "{nickname}" not in first_value
                    or "{user_id}" not in first_value
                    or "{earned}" not in first_value
                    or "{topups}" not in first_value
                    or "{ref_link}" not in first_value
                )
                if needs_reset:
                    from bot.member_texts import PROFILE_TEMPLATE

                    patched = PROFILE_TEMPLATE
                    await db.execute(
                        """
                        UPDATE bot_stage_messages
                        SET value = ?, media_type = ?, media_file_id = ?
                        WHERE id = ?
                        """,
                        (patched, media_type, media_file_id, first_id),
                    )
                    await db.execute(
                        """
                        INSERT INTO bot_texts (key, value, media_type, media_file_id)
                        VALUES ('profile', ?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET
                            value = excluded.value,
                            media_type = excluded.media_type,
                            media_file_id = excluded.media_file_id
                        """,
                        (patched, media_type, media_file_id),
                    )

            await db.commit()

    async def list_stage_messages(self, key: str) -> list[StageContent]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT id, stage_key, position, value, media_type, media_file_id, delay_after_sec
                FROM bot_stage_messages
                WHERE stage_key = ?
                ORDER BY position ASC, id ASC
                """,
                (key,),
            )
            rows = await cursor.fetchall()
            if rows:
                return [
                    StageContent(
                        key=str(row["stage_key"]),
                        text=str(row["value"] or ""),
                        media_type=row["media_type"],
                        media_file_id=row["media_file_id"],
                        message_id=int(row["id"]),
                        position=int(row["position"]),
                        delay_after_sec=int(row["delay_after_sec"] or 0),
                    )
                    for row in rows
                ]

        _title, fallback = default_texts.TEXT_KEYS.get(key, (key, key))
        return [StageContent(key=key, text=fallback, message_id=None, position=0)]

    async def get_stage(self, key: str) -> StageContent:
        messages = await self.list_stage_messages(key)
        return messages[0]

    async def get_text(self, key: str) -> str:
        return (await self.get_stage(key)).text

    async def get_stage_message(self, message_id: int) -> StageContent | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT id, stage_key, position, value, media_type, media_file_id, delay_after_sec
                FROM bot_stage_messages
                WHERE id = ?
                """,
                (message_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            return StageContent(
                key=str(row["stage_key"]),
                text=str(row["value"] or ""),
                media_type=row["media_type"],
                media_file_id=row["media_file_id"],
                message_id=int(row["id"]),
                position=int(row["position"]),
                delay_after_sec=int(row["delay_after_sec"] or 0),
            )

    async def _next_position(self, db: aiosqlite.Connection, key: str) -> int:
        row = await (
            await db.execute(
                "SELECT COALESCE(MAX(position), -1) FROM bot_stage_messages WHERE stage_key = ?",
                (key,),
            )
        ).fetchone()
        return int(row[0]) + 1 if row else 0

    async def _sync_legacy_text(self, db: aiosqlite.Connection, key: str) -> None:
        cursor = await db.execute(
            """
            SELECT value, media_type, media_file_id
            FROM bot_stage_messages
            WHERE stage_key = ?
            ORDER BY position ASC, id ASC
            LIMIT 1
            """,
            (key,),
        )
        row = await cursor.fetchone()
        if row is None:
            return
        await db.execute(
            """
            INSERT INTO bot_texts (key, value, media_type, media_file_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                media_type = excluded.media_type,
                media_file_id = excluded.media_file_id
            """,
            (key, row[0] or "", row[1], row[2]),
        )

    async def add_stage_message(
        self,
        key: str,
        value: str,
        *,
        media_type: str | None = None,
        media_file_id: str | None = None,
    ) -> StageContent:
        async with aiosqlite.connect(self.path) as db:
            position = await self._next_position(db, key)
            cursor = await db.execute(
                """
                INSERT INTO bot_stage_messages (
                    stage_key, position, value, media_type, media_file_id, delay_after_sec
                ) VALUES (?, ?, ?, ?, ?, 0)
                """,
                (key, position, value, media_type, media_file_id),
            )
            await self._sync_legacy_text(db, key)
            await db.commit()
            message_id = int(cursor.lastrowid)
        content = await self.get_stage_message(message_id)
        assert content is not None
        return content

    async def replace_stage_message(
        self,
        message_id: int,
        value: str,
        *,
        media_type: str | None = None,
        media_file_id: str | None = None,
        clear_media: bool = False,
    ) -> StageContent | None:
        current = await self.get_stage_message(message_id)
        if current is None:
            return None
        if clear_media:
            media_type = None
            media_file_id = None
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE bot_stage_messages
                SET value = ?, media_type = ?, media_file_id = ?
                WHERE id = ?
                """,
                (value, media_type, media_file_id, message_id),
            )
            await self._sync_legacy_text(db, current.key)
            await db.commit()
        return await self.get_stage_message(message_id)

    async def delete_stage_message(self, message_id: int) -> str | None:
        current = await self.get_stage_message(message_id)
        if current is None:
            return None
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM bot_stage_messages WHERE id = ?", (message_id,))
            # Re-pack positions
            cursor = await db.execute(
                """
                SELECT id FROM bot_stage_messages
                WHERE stage_key = ?
                ORDER BY position ASC, id ASC
                """,
                (current.key,),
            )
            rows = await cursor.fetchall()
            for index, row in enumerate(rows):
                await db.execute(
                    "UPDATE bot_stage_messages SET position = ? WHERE id = ?",
                    (index, row[0]),
                )
            # Ensure stage still has at least an empty placeholder for known keys.
            if not rows and current.key in default_texts.TEXT_KEYS:
                _title, fallback = default_texts.TEXT_KEYS[current.key]
                await db.execute(
                    """
                    INSERT INTO bot_stage_messages (
                        stage_key, position, value, media_type, media_file_id, delay_after_sec
                    ) VALUES (?, 0, ?, NULL, NULL, 0)
                    """,
                    (current.key, fallback),
                )
            await self._sync_legacy_text(db, current.key)
            await db.commit()
        return current.key

    async def set_stage(
        self,
        key: str,
        value: str,
        *,
        media_type: str | None = None,
        media_file_id: str | None = None,
        clear_media: bool = False,
    ) -> StageContent:
        """Replace the whole stage with a single message (used for button text)."""
        if clear_media:
            media_type = None
            media_file_id = None
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "DELETE FROM bot_stage_messages WHERE stage_key = ?",
                (key,),
            )
            cursor = await db.execute(
                """
                INSERT INTO bot_stage_messages (
                    stage_key, position, value, media_type, media_file_id, delay_after_sec
                ) VALUES (?, 0, ?, ?, ?, 0)
                """,
                (key, value, media_type, media_file_id),
            )
            await self._sync_legacy_text(db, key)
            await db.commit()
            message_id = int(cursor.lastrowid)
        content = await self.get_stage_message(message_id)
        assert content is not None
        return content

    async def set_delay_after(self, message_id: int, seconds: int) -> StageContent | None:
        seconds = max(0, min(int(seconds), 600))
        current = await self.get_stage_message(message_id)
        if current is None:
            return None
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE bot_stage_messages SET delay_after_sec = ? WHERE id = ?",
                (seconds, message_id),
            )
            await db.commit()
        return await self.get_stage_message(message_id)

    async def set_text(self, key: str, value: str) -> None:
        await self.set_stage(key, value, clear_media=True)

    async def has_application(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT 1 FROM applications WHERE user_id = ? LIMIT 1",
                (user_id,),
            )
            row = await cursor.fetchone()
            return row is not None

    async def has_pending_application(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                SELECT 1 FROM applications
                WHERE user_id = ? AND status = 'pending'
                LIMIT 1
                """,
                (user_id,),
            )
            row = await cursor.fetchone()
            return row is not None

    async def clear_rejected_application(self, user_id: int) -> bool:
        """Remove a rejected application so the user can apply again."""
        app = await self.get_application(user_id)
        if app is None or app.status != "rejected":
            return False
        await self.delete_application(user_id)
        return True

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

    @staticmethod
    def _make_ref_code() -> str:
        alphabet = string.ascii_letters + string.digits
        return "ref_" + "".join(secrets.choice(alphabet) for _ in range(16))

    async def ensure_member(
        self,
        *,
        user_id: int,
        nickname: str,
        percent: float = 70.0,
    ) -> Member:
        existing = await self.get_member(user_id)
        if existing is not None:
            return existing

        joined_at = datetime.now(timezone.utc).strftime("%d.%m.%Y")
        ref_code = self._make_ref_code()
        async with aiosqlite.connect(self.path) as db:
            for _ in range(5):
                try:
                    await db.execute(
                        """
                        INSERT INTO members (
                            user_id, nickname, joined_at, earned, percent, ref_code
                        ) VALUES (?, ?, ?, 0, ?, ?)
                        """,
                        (user_id, nickname, joined_at, percent, ref_code),
                    )
                    await db.commit()
                    break
                except aiosqlite.IntegrityError:
                    ref_code = self._make_ref_code()
            else:
                raise RuntimeError("Could not allocate referral code")
        member = await self.get_member(user_id)
        assert member is not None
        return member

    async def get_member(self, user_id: int) -> Member | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT user_id, nickname, joined_at, earned, percent, ref_code
                FROM members
                WHERE user_id = ?
                """,
                (user_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            return Member(
                user_id=int(row["user_id"]),
                nickname=str(row["nickname"]),
                joined_at=str(row["joined_at"]),
                earned=float(row["earned"]),
                percent=float(row["percent"]),
                ref_code=str(row["ref_code"]),
            )

    async def is_accepted_member(self, user_id: int) -> bool:
        """Accepted application OR already in members table = work menu only."""
        app = await self.get_application(user_id)
        if app is not None and app.status == "accepted":
            return True
        return await self.get_member(user_id) is not None

    async def list_members(self, *, limit: int = 40) -> list[Member]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT user_id, nickname, joined_at, earned, percent, ref_code
                FROM members
                ORDER BY joined_at DESC, user_id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
        return [
            Member(
                user_id=int(row["user_id"]),
                nickname=str(row["nickname"]),
                joined_at=str(row["joined_at"]),
                earned=float(row["earned"]),
                percent=float(row["percent"]),
                ref_code=str(row["ref_code"]),
            )
            for row in rows
        ]

    async def find_member(self, query: str) -> Member | None:
        raw = (query or "").strip()
        if not raw:
            return None
        if raw.startswith("@"):
            username = raw[1:].strip().lower()
            async with aiosqlite.connect(self.path) as db:
                db.row_factory = aiosqlite.Row
                cursor = await db.execute(
                    """
                    SELECT m.user_id, m.nickname, m.joined_at, m.earned, m.percent, m.ref_code
                    FROM members m
                    LEFT JOIN applications a ON a.user_id = m.user_id
                    WHERE lower(m.nickname) = ?
                       OR lower(COALESCE(a.username, '')) = ?
                    LIMIT 1
                    """,
                    (username, username),
                )
                row = await cursor.fetchone()
            if row is None:
                return None
            return Member(
                user_id=int(row["user_id"]),
                nickname=str(row["nickname"]),
                joined_at=str(row["joined_at"]),
                earned=float(row["earned"]),
                percent=float(row["percent"]),
                ref_code=str(row["ref_code"]),
            )
        if raw.isdigit():
            return await self.get_member(int(raw))
        # nickname search
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT user_id, nickname, joined_at, earned, percent, ref_code
                FROM members
                WHERE lower(nickname) = lower(?)
                LIMIT 1
                """,
                (raw,),
            )
            row = await cursor.fetchone()
        if row is None:
            return None
        return Member(
            user_id=int(row["user_id"]),
            nickname=str(row["nickname"]),
            joined_at=str(row["joined_at"]),
            earned=float(row["earned"]),
            percent=float(row["percent"]),
            ref_code=str(row["ref_code"]),
        )

    async def set_member_earned(self, user_id: int, earned: float) -> Member | None:
        earned = max(0.0, float(earned))
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE members SET earned = ? WHERE user_id = ?",
                (earned, user_id),
            )
            await db.commit()
        return await self.get_member(user_id)

    async def set_member_percent(self, user_id: int, percent: float) -> Member | None:
        percent = max(0.0, min(100.0, float(percent)))
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE members SET percent = ? WHERE user_id = ?",
                (percent, user_id),
            )
            await db.commit()
        return await self.get_member(user_id)

    async def list_topups(self, user_id: int) -> list[TopUp]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT id, user_id, title, amount, created_at
                FROM member_topups
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (user_id,),
            )
            rows = await cursor.fetchall()
        return [
            TopUp(
                id=int(row["id"]),
                user_id=int(row["user_id"]),
                title=str(row["title"]),
                amount=float(row["amount"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    async def add_topup(
        self, user_id: int, *, title: str, amount: float
    ) -> TopUp:
        title = (title or "Ворк").strip()[:64] or "Ворк"
        amount = float(amount)
        created_at = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M")
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                INSERT INTO member_topups (user_id, title, amount, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, title, amount, created_at),
            )
            await db.commit()
            topup_id = int(cursor.lastrowid)
        return TopUp(
            id=topup_id,
            user_id=user_id,
            title=title,
            amount=amount,
            created_at=created_at,
        )

    async def delete_topup(self, topup_id: int) -> int | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT user_id FROM member_topups WHERE id = ?",
                (topup_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            user_id = int(row[0])
            await db.execute("DELETE FROM member_topups WHERE id = ?", (topup_id,))
            await db.commit()
        return user_id

    async def get_link(self, key: str) -> str:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT url FROM bot_links WHERE key = ?",
                (key,),
            )
            row = await cursor.fetchone()
            if row and row[0]:
                return str(row[0])
        return DEFAULT_LINKS.get(key, "https://t.me/")

    async def set_link(self, key: str, url: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO bot_links (key, url) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET url = excluded.url
                """,
                (key, url),
            )
            await db.commit()
