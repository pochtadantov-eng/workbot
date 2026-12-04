import pytest

from workfeed.templates import (
    DEFAULT_DIRECTIONS,
    random_work_fields,
    render_random_post,
)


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


def test_load_settings_requires_dedicated_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from workfeed import config

    monkeypatch.delenv("WORKFEED_BOT_TOKEN", raising=False)
    monkeypatch.setenv("BOT_TOKEN", "recruit:token")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@ch")
    with pytest.raises(RuntimeError, match="WORKFEED_BOT_TOKEN"):
        config.load_settings()


def test_load_settings_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "2:workfeed")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@green_works")
    monkeypatch.setenv("ADMIN_IDS", "8557314630")
    monkeypatch.setenv("WORKFEED_AUTO_POST", "1")
    monkeypatch.setenv("WORKFEED_INTERVAL_MIN_MINUTES", "30")
    monkeypatch.setenv("WORKFEED_INTERVAL_MAX_MINUTES", "60")
    settings = config.load_settings()
    assert settings.channel_id == "@green_works"
    assert settings.bot_token == "2:workfeed"
    assert settings.auto_post is True
    assert settings.interval_min_sec == 30 * 60
    assert settings.interval_max_sec == 60 * 60
    assert settings.is_admin(8557314630, "kopimastera")
