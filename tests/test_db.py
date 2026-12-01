from pathlib import Path

import pytest

from bot.db import ApplicationStore


@pytest.mark.asyncio
async def test_save_and_detect_application(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    assert await store.has_application(42) is False

    saved = await store.save_application(
        user_id=42,
        username="friend",
        full_name="Test User",
        source="От друга",
        answers="1) 20\n2) 3 часа\n3) нет",
    )

    assert saved.user_id == 42
    assert await store.has_application(42) is True

    loaded = await store.get_application(42)
    assert loaded is not None
    assert loaded.source == "От друга"
    assert "3 часа" in loaded.answers


@pytest.mark.asyncio
async def test_duplicate_insert_raises(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    await store.save_application(
        user_id=7,
        username=None,
        full_name="A",
        source="реклама",
        answers="1) 25",
    )

    with pytest.raises(Exception):
        await store.save_application(
            user_id=7,
            username=None,
            full_name="A",
            source="реклама",
            answers="повтор",
        )
