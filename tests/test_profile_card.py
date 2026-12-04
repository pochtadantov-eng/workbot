from pathlib import Path

import pytest

from bot.db import ApplicationStore, Member, TopUp
from bot.member_menu import format_topups_text, render_profile_text
from bot.member_texts import PROFILE_TEMPLATE
from bot.profile_card import render_profile_card


def test_render_profile_card_contains_id_bytes() -> None:
    member = Member(
        user_id=962065293,
        nickname="Claps555",
        joined_at="02.12.2026",
        earned=12.5,
        percent=70,
        ref_code="ref_test",
    )
    topups = [
        TopUp(
            id=1,
            user_id=member.user_id,
            title="Heleket",
            amount=10.0,
            created_at="02.12.2026 10:00",
        )
    ]
    png = render_profile_card(member, avatar_bytes=None, topups=topups)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(png) > 1000


def test_profile_text_includes_topups() -> None:
    member = Member(
        user_id=1,
        nickname="A",
        joined_at="01.01.2026",
        earned=1.0,
        percent=70,
        ref_code="ref_x",
    )
    topups = [
        TopUp(id=1, user_id=1, title="Binance", amount=5.0, created_at="today")
    ]
    text = render_profile_text(PROFILE_TEMPLATE, member, "GreenTM_bot", topups=topups)
    assert "Binance" in text
    assert "5.0$" in text
    assert format_topups_text([]) == "пока нет"


@pytest.mark.asyncio
async def test_member_earned_and_topups(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    member = await store.ensure_member(user_id=42, nickname="Gayedud")
    updated = await store.set_member_earned(42, 99.5)
    assert updated is not None
    assert updated.earned == 99.5
    topup = await store.add_topup(42, title="Heleket", amount=15.5)
    assert topup.title == "Heleket"
    listed = await store.list_topups(42)
    assert len(listed) == 1
    assert await store.find_member("42") is not None
    assert await store.find_member("Gayedud") is not None
    deleted_user = await store.delete_topup(topup.id)
    assert deleted_user == 42
    assert await store.list_topups(42) == []
    assert member.user_id == 42
