from pathlib import Path

import pytest

from bot.db import ApplicationStore
from bot.form_message import build_application_form_message


@pytest.mark.asyncio
async def test_combined_form_message(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    await store.set_stage("application_form_intro", "Заполните анкету ниже 👇")
    await store.set_stage("application_form", "1) Возраст\n2) Время")

    combined = await build_application_form_message(store)
    assert "Заполните анкету ниже" in combined.text
    assert "1) Возраст" in combined.text
    assert combined.text.count("\n\n") >= 1
