import pytest

from workfeed.templates import (
    DEFAULT_DIRECTIONS,
    format_work_post,
    random_work_fields,
    render_random_post,
)


def test_format_work_post_wraps_plain_text() -> None:
    text = format_work_post("@dude — $120 Heleket")
    assert "💰" in text
    assert "@dude" in text


def test_format_work_post_keeps_ready_caption() -> None:
    raw = "💰 <b>ВОРК</b>\n@x"
    assert format_work_post(raw) == raw


def test_random_post_fills_only_variable_fields() -> None:
    text = render_random_post(
        usernames=("@alpha", "@beta"),
        directions=("Heleket REF", "Яндекс"),
    )
    assert "💰" in text
    assert "Воркер:" in text
    assert "Направление:" in text
    assert "Сумма:" in text
    assert "Время:" in text
    assert ("@alpha" in text) or ("@beta" in text)
    assert ("Heleket REF" in text) or ("Яндекс" in text)


def test_random_fields_use_pools() -> None:
    fields = random_work_fields(
        usernames=("@only",),
        directions=("XROCKET | Cryptobot",),
    )
    assert fields["username"] == "@only"
    assert fields["direction"] == "XROCKET | Cryptobot"
    assert fields["amount"].isdigit()
    assert fields["time"]


def test_default_directions_match_active_offers() -> None:
    assert "Binance" not in DEFAULT_DIRECTIONS
    assert "Майнинг" not in DEFAULT_DIRECTIONS
    assert "Heleket REF" in DEFAULT_DIRECTIONS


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
