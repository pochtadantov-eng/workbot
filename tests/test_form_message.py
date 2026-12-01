from pathlib import Path

import pytest

from bot.db import ApplicationStore
from bot.form_message import build_application_form_message


@pytest.mark.asyncio
async def test_form_message_uses_application_form_only(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    await store.set_stage(
        "application_form",
        "Заполните анкету ниже 👇\n\n1) Возраст\n2) Время",
    )

    content = await build_application_form_message(store)
    assert content.key == "application_form"
    assert "Заполните анкету ниже" in content.text
    assert "1) Возраст" in content.text
