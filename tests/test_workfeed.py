from pathlib import Path

import pytest

from workfeed.store import WorkfeedStore
from workfeed.templates import AMOUNT_CHOICES, POST_TEMPLATE, render_random_post


def test_random_post_uses_dollars() -> None:
    text, amount = render_random_post(username="@alpha", amount=150)
    assert "₽" not in text
    assert "150" in text
    assert amount == 150
    assert "мин назад" not in text
    assert "Воркер 105" in text and "Куратор 45" in text
    assert "tg-emoji" in text
    assert 'emoji-id="5409048419211682843"' in text


def test_profit_split_example_90() -> None:
    text, amount = render_random_post(username="@w", amount=90)
    assert amount == 90
    assert "Воркер 63" in text and "Куратор 27" in text


def test_owner_and_curator_get_flat_profit() -> None:
    owner, _ = render_random_post(username="@kopimastera", amount=90)
    assert "Профит: 90" in owner
    assert "Воркер 63" not in owner
    assert "/ Куратор" not in owner
    assert "tg-emoji" in owner

    curator, _ = render_random_post(username="@Taynodaro", amount=90)
    assert "Профит: 90" in curator
    assert "Воркер 63" not in curator


def test_new_usernames_in_default_pool() -> None:
    from workfeed.templates import DEFAULT_USERNAMES

    for name in ("@pavlik_chernovorec", "@danuton", "@Claps555"):
        assert name in DEFAULT_USERNAMES


def test_legacy_time_template_upgraded(tmp_path: Path) -> None:
    import json

    from workfeed.templates import LEGACY_POST_TEMPLATE

    path = tmp_path / "wf.json"
    path.write_text(
        json.dumps(
            {
                "interval_min_minutes": 40,
                "interval_max_minutes": 90,
                "default_limits": {"min_usd": 100, "max_usd": 800},
                "user_limits": {},
                "daily_amounts": {},
                "post_template": LEGACY_POST_TEMPLATE,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    store = WorkfeedStore.load(path)
    assert store.post_template == POST_TEMPLATE
    assert "Время:" not in store.post_template
    assert "tg-emoji" in store.post_template


def test_custom_template_time_line_upgraded(tmp_path: Path) -> None:
    import json

    path = tmp_path / "wf.json"
    custom = (
        '<tg-emoji emoji-id="1">💰</tg-emoji> ВОРК\n'
        "Воркер: {username}\n"
        "┠ {time}\n"
        "GREEN"
    )
    path.write_text(
        json.dumps(
            {
                "interval_min_minutes": 40,
                "interval_max_minutes": 90,
                "default_limits": {"min_usd": 100, "max_usd": 800},
                "user_limits": {},
                "daily_amounts": {},
                "post_template": custom,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    store = WorkfeedStore.load(path)
    assert "{time}" not in store.post_template
    assert "emoji-id=\"1\"" in store.post_template
    assert "{profit}" in store.post_template
    text, _ = render_random_post(username="@u", amount=100, template=store.post_template)
    assert "мин назад" not in text
    assert "Воркер 70" in text and "Куратор 30" in text


def test_amount_choices_are_usd() -> None:
    assert max(AMOUNT_CHOICES) < 2000


def test_store_usd_caps(tmp_path: Path) -> None:
    path = tmp_path / "wf.json"
    store = WorkfeedStore.load(path, default_min=100, default_max=500)
    store.set_worker_amounts(45, 200)
    store.set_user_limits("@a", 0, 200)
    assert store.eligible_usernames(["@a", "@b"], min_amount=45) == ["@b"]
    store.record_amount("@b", 100)
    assert store.amount_today("@b") == 100
    eligible = store.eligible_usernames(["@a", "@b"], min_amount=45)
    assert set(eligible) == {"@a", "@b"}
    store.record_amount("@a", 200)
    assert store.eligible_usernames(["@a", "@b"], min_amount=45) == ["@b"]


def test_vip_and_worker_amount_ranges(tmp_path: Path) -> None:
    store = WorkfeedStore.load(tmp_path / "wf.json")
    store.set_vip_amounts(1500, 5000)
    store.set_worker_amounts(40, 200)
    store.set_vip_daily(2000, 15000)
    store.set_default_limits(50, 600)

    assert store.amount_range_for("@kopimastera").min_usd == 1500
    assert store.amount_range_for("@danuton").max_usd == 200
    assert store.limits_for("@Taynodaro").max_usd == 15000
    assert store.limits_for("@Claps555").max_usd == 600

    vip_amt = store.pick_amount("@kopimastera")
    assert vip_amt is not None
    assert 1500 <= vip_amt <= 5000

    worker_amt = store.pick_amount("@pavlik_chernovorec")
    assert worker_amt is not None
    assert 40 <= worker_amt <= 200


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


def test_custom_post_template_persists(tmp_path: Path) -> None:
    path = tmp_path / "wf.json"
    store = WorkfeedStore.load(path)
    assert store.post_template == POST_TEMPLATE
    custom = "Воркер {username} сделал {direction} на ${amount} ({time})"
    store.set_post_template(custom)
    reloaded = WorkfeedStore.load(path)
    assert reloaded.post_template == custom
    text, amount = render_random_post(
        username="@kopimastera", amount=120, template=reloaded.post_template
    )
    assert "@kopimastera" in text
    assert "120" in text
    assert amount == 120
    assert "ВОРК" not in text


def test_invalid_template_rejected(tmp_path: Path) -> None:
    store = WorkfeedStore.load(tmp_path / "wf.json")
    with pytest.raises(ValueError):
        store.set_post_template("bad {unknown_field}")


def test_premium_emoji_html_template_roundtrip(tmp_path: Path) -> None:
    store = WorkfeedStore.load(tmp_path / "wf.json")
    custom = (
        '💰 <tg-emoji emoji-id="5368324170671202286">👍</tg-emoji> '
        "ворк от {username} · {direction} · ${amount} · {time}"
    )
    store.set_post_template(custom)
    reloaded = WorkfeedStore.load(tmp_path / "wf.json")
    assert 'emoji-id="5368324170671202286"' in reloaded.post_template
    text, _ = render_random_post(
        username="@Taynodaro", amount=90, template=reloaded.post_template
    )
    assert 'emoji-id="5368324170671202286"' in text
    assert "@Taynodaro" in text


def test_live_split_template_flattens_for_curator() -> None:
    tmpl = (
        "ВОРК\n"
        "Воркер: {username}\n"
        "┠ Сумма: {amount}$\n"
        "┠ Профит: Воркер {worker_amount}"
        '<tg-emoji emoji-id="5409048419211682843">💵</tg-emoji>'
        " / Куратор {curator_amount}"
        '<tg-emoji emoji-id="5409048419211682843">💵</tg-emoji>\n'
    )
    from workfeed.templates import normalize_profit_line

    upgraded = normalize_profit_line(tmpl)
    assert "{profit}" in upgraded
    text, _ = render_random_post(
        username="@Taynodaro", amount=90, template=upgraded
    )
    assert "Профит: 90" in text
    assert "Воркер 63" not in text
    worker_text, _ = render_random_post(
        username="@danuton", amount=90, template=upgraded
    )
    assert "Воркер 63" in worker_text and "Куратор 27" in worker_text
