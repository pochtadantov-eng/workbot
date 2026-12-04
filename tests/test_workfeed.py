from pathlib import Path

import pytest

from workfeed.store import WorkfeedStore
from workfeed.templates import AMOUNT_CHOICES, render_random_post


def test_random_post_uses_dollars() -> None:
    text, amount = render_random_post(username="@alpha", amount=150)
    assert "$" in text
    assert "₽" not in text
    assert "150" in text
    assert amount == 150


def test_amount_choices_are_usd() -> None:
    assert max(AMOUNT_CHOICES) < 2000


def test_store_usd_caps(tmp_path: Path) -> None:
    path = tmp_path / "wf.json"
    store = WorkfeedStore.load(path, default_min=100, default_max=500)
    store.set_user_limits("@a", 0, 200)
    assert store.eligible_usernames(["@a", "@b"], min_amount=45) == ["@b"]
    store.record_amount("@b", 100)
    assert store.amount_today("@b") == 100
    eligible = store.eligible_usernames(["@a", "@b"], min_amount=45)
    assert set(eligible) == {"@a", "@b"}
    store.record_amount("@a", 200)
    assert store.eligible_usernames(["@a", "@b"], min_amount=45) == ["@b"]


def test_load_settings_usd_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "2:workfeed")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@green_works")
    monkeypatch.setenv("WORKFEED_STORE_PATH", str(tmp_path / "s.json"))
    monkeypatch.delenv("WORKFEED_DAILY_MIN", raising=False)
    monkeypatch.delenv("WORKFEED_DAILY_MAX", raising=False)
    settings = config.load_settings()
    assert settings.daily_min == 100
    assert settings.daily_max == 800
