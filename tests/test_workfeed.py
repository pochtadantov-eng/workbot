from pathlib import Path

import pytest

from workfeed.store import WorkfeedStore
from workfeed.templates import AMOUNT_CHOICES, render_random_post


def test_random_post_uses_rubles() -> None:
    text, amount = render_random_post(username="@alpha", amount=12_000)
    assert "₽" in text
    assert "12 000" in text or "12000" in text
    assert amount == 12_000
    assert "$" not in text


def test_amount_choices_are_rubles() -> None:
    assert min(AMOUNT_CHOICES) >= 1000


def test_store_ruble_caps(tmp_path: Path) -> None:
    path = tmp_path / "wf.json"
    store = WorkfeedStore.load(
        path,
        default_min=5_000,
        default_max=20_000,
    )
    store.set_user_limits("@a", 0, 10_000)
    assert store.eligible_usernames(["@a", "@b"], min_amount=2_500) == ["@b"]
    store.record_amount("@b", 5_000)
    assert store.amount_today("@b") == 5_000
    # @b reached min; both still under max
    eligible = store.eligible_usernames(["@a", "@b"], min_amount=2_500)
    assert set(eligible) == {"@a", "@b"}
    store.record_amount("@a", 10_000)
    assert store.eligible_usernames(["@a", "@b"], min_amount=2_500) == ["@b"]


def test_load_settings_ruble_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from workfeed import config

    monkeypatch.setenv("WORKFEED_BOT_TOKEN", "2:workfeed")
    monkeypatch.setenv("WORKFEED_CHANNEL_ID", "@green_works")
    monkeypatch.setenv("WORKFEED_STORE_PATH", str(tmp_path / "s.json"))
    monkeypatch.delenv("WORKFEED_DAILY_MIN", raising=False)
    monkeypatch.delenv("WORKFEED_DAILY_MAX", raising=False)
    settings = config.load_settings()
    assert settings.daily_min == 5000
    assert settings.daily_max == 40000
