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
    assert saved.status == "pending"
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


@pytest.mark.asyncio
async def test_accept_and_edit_texts(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    await store.save_application(
        user_id=10,
        username="u",
        full_name="Name",
        source="tg",
        answers="ok",
    )
    updated = await store.set_status(10, "accepted")
    assert updated is not None
    assert updated.status == "accepted"

    welcome = await store.get_text("welcome")
    assert "GREEN PROJECT" in welcome
    await store.set_text("welcome", "🔥 Новый текст")
    assert await store.get_text("welcome") == "🔥 Новый текст"

    pending = await store.list_applications(status="pending")
    assert pending == []
    accepted = await store.list_applications(status="accepted")
    assert len(accepted) == 1


@pytest.mark.asyncio
async def test_stage_media_roundtrip(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    saved = await store.set_stage(
        "welcome",
        "Текст с фото",
        media_type="photo",
        media_file_id="AgACAgIAAxkBA",
    )
    assert saved.has_media is True
    assert saved.media_type == "photo"
    assert saved.media_file_id == "AgACAgIAAxkBA"

    cleared = await store.set_stage("welcome", "Только текст", clear_media=True)
    assert cleared.has_media is False
    assert cleared.text == "Только текст"


@pytest.mark.asyncio
async def test_multiple_stage_messages(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    await store.set_stage("welcome", "Сообщение 1")
    second = await store.add_stage_message(
        "welcome",
        "Сообщение 2",
        media_type="animation",
        media_file_id="CgACAgIAAxkBA",
    )
    messages = await store.list_stage_messages("welcome")
    assert len(messages) == 2
    assert messages[0].text == "Сообщение 1"
    assert messages[1].message_id == second.message_id
    assert messages[1].has_media is True

    await store.delete_stage_message(second.message_id)
    left = await store.list_stage_messages("welcome")
    assert len(left) == 1
    assert left[0].text == "Сообщение 1"


@pytest.mark.asyncio
async def test_delay_after_between_messages(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    first = await store.set_stage("welcome", "A")
    await store.add_stage_message("welcome", "B")
    updated = await store.set_delay_after(first.message_id, 5)
    assert updated is not None
    assert updated.delay_after_sec == 5
    messages = await store.list_stage_messages("welcome")
    assert messages[0].delay_after_sec == 5
    assert messages[1].delay_after_sec == 0
