from pathlib import Path

import pytest

from bot.db import ApplicationStore


@pytest.mark.asyncio
async def test_rejected_user_can_clear_and_reapply(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    await store.save_application(
        user_id=7,
        username="u",
        full_name="User",
        source="",
        answers="1\n2\n3",
    )
    await store.set_status(7, "rejected")

    assert await store.has_application(7) is True
    assert await store.has_pending_application(7) is False
    assert await store.clear_rejected_application(7) is True
    assert await store.has_application(7) is False

    await store.save_application(
        user_id=7,
        username="u",
        full_name="User",
        source="",
        answers="19\n3h\nyes",
    )
    assert await store.has_pending_application(7) is True
