from pathlib import Path

import pytest

from workfeed.store import WorkfeedStore
from workfeed.templates import DEFAULT_DIRECTIONS, random_work_fields, render_random_post


def test_random_post_fills_only_variable_fields() -> None:
    text = render_random_post(
        usernames=("@alpha", "@beta"),
        directions=("Heleket REF", "Яндекс"),
    )
    assert "Воркер:" in text
    assert ("@alpha" in text) or ("@beta" in text)


def test_forced_username() -> None:
    fields = random_work_fields(username="@onlyme", directions=("Яндекс",))
    assert fields["username"] == "@onlyme"


def test_default_directions_match_active_offers() -> None:
    assert "Binance" not in DEFAULT_DIRECTIONS
    assert "Heleket REF" in DEFAULT_DIRECTIONS


def test_store_interval_and_daily_caps(tmp_path: Path) -> None:
    path = tmp_path / "wf.json"
    store = WorkfeedStore.load(path, interval_min_minutes=40, interval_max_minutes=90)
    store.set_interval(15, 25)
    assert store.interval_min_minutes == 15
    assert store.interval_max_minutes == 25

    store.set_default_limits(1, 2)
    store.set_user_limits("@a", 0, 1)
    assert store.limits_for("@a").max_posts == 1
    assert store.limits_for("@b").max_posts == 2

    # @b is under daily min → preferred over @a (min=0 already satisfied)
    assert store.eligible_usernames(["@a", "@b"]) == ["@b"]
    store.record_post("@b")
    store.record_post("@b")  # @b hits max=2
    eligible = store.eligible_usernames(["@a", "@b"])
    assert eligible == ["@a"]  # only @a still under max
    store.record_post("@a")
    assert store.eligible_usernames(["@a", "@b"]) == []


def test_load_settings_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "2:workfeed")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@green_works")
    monkeypatch.setenv("ADMIN_IDS", "8557314630")
    monkeypatch.setenv("WORKFEED_DAILY_MIN", "1")
    monkeypatch.setenv("WORKFEED_DAILY_MAX", "4")
    monkeypatch.setenv("WORKFEED_STORE_PATH", str(tmp_path / "s.json"))
    settings = config.load_settings()
    assert settings.daily_min == 1
    assert settings.daily_max == 4
    assert settings.bot_token == "2:workfeed"
