from pathlib import Path

import pytest

from bot.db import ApplicationStore
from bot.form_message import build_application_form_messages


@pytest.mark.asyncio
async def test_form_messages_supports_multiple(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    await store.set_stage("application_form", "Первое")
    await store.add_stage_message("application_form", "Второе")

    messages = await build_application_form_messages(store)
    assert len(messages) == 2
    assert messages[0].text == "Первое"
    assert messages[1].text == "Второе"
