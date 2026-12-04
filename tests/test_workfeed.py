import os

import pytest

from workfeed.templates import format_work_post


def test_format_work_post_wraps_plain_text() -> None:
    text = format_work_post("@dude — $120 Heleket")
    assert "💰" in text
    assert "@dude" in text
    assert "$120" in text


def test_format_work_post_keeps_ready_caption() -> None:
    raw = "💰 <b>ВОРК</b>\n@x"
    assert format_work_post(raw) == raw


def test_load_settings_requires_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "1:token")
    monkeypatch.delenv("WORKFEED_CHANNEL_ID", raising=False)
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="WORKFEED_CHANNEL_ID"):
        config.load_settings()


def test_load_settings_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "1:token")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@green_works")
    monkeypatch.setenv("ADMIN_IDS", "8557314630")
    settings = config.load_settings()
    assert settings.channel_id == "@green_works"
    assert settings.is_admin(8557314630, "kopimastera")
    assert not settings.is_admin(1, "other")
