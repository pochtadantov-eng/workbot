from pathlib import Path

import pytest

from bot.db import ApplicationStore
from bot.member_menu import member_menu_keyboard, render_profile_text, share_profile_url
from bot.member_texts import PROFILE_TEMPLATE


@pytest.mark.asyncio
async def test_ensure_member_and_profile_render(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()

    member = await store.ensure_member(user_id=42, nickname="Gayedud")
    again = await store.ensure_member(user_id=42, nickname="Other")
    assert again.ref_code == member.ref_code
    assert member.nickname == "Gayedud"

    text = render_profile_text(PROFILE_TEMPLATE, member, "GreenTM_bot")
    assert "Gayedud" in text
    assert "42" in text
    assert member.ref_code in text
    assert "70%" in text

    share = share_profile_url(
        f"https://t.me/GreenTM_bot?start={member.ref_code}",
        member.nickname,
    )
    assert share.startswith("https://t.me/share/url?")


@pytest.mark.asyncio
async def test_default_links_exist(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    assert (await store.get_link("channel")).startswith("http")
    await store.set_link("channel", "https://t.me/example_channel")
    assert await store.get_link("channel") == "https://t.me/example_channel"


@pytest.mark.asyncio
async def test_member_keyboard_uses_editable_labels(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    await store.set_text("btn_profile", "💚 Мой профиль")
    await store.set_text(
        "btn_directions",
        '<tg-emoji emoji-id="5010356285980280127">🔵</tg-emoji> Направления',
    )
    keyboard = await member_menu_keyboard(store)
    labels = [btn.text for row in keyboard.inline_keyboard for btn in row]
    callbacks = [btn.callback_data for row in keyboard.inline_keyboard for btn in row]
    icons = [
        btn.icon_custom_emoji_id for row in keyboard.inline_keyboard for btn in row
    ]
    assert "📋 Меню" not in labels  # Menu is reply-keyboard only
    assert "💚 Мой профиль" in labels
    assert "Направления" in labels
    assert "5010356285980280127" in icons
    assert "member:menu" not in callbacks
    assert "member:profile" in callbacks
    assert "member:directions" in callbacks


@pytest.mark.asyncio
async def test_accepted_or_member_row_unlocks_work_menu(tmp_path: Path) -> None:
    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    assert await store.is_accepted_member(99) is False
    await store.ensure_member(user_id=99, nickname="Worker")
    assert await store.is_accepted_member(99) is True

    await store.save_application(
        user_id=100,
        username="u",
        full_name="User",
        source="",
        answers="1\n2\n3",
    )
    await store.set_status(100, "accepted")
    assert await store.is_accepted_member(100) is True


def test_admin_keyboard_is_not_persistent() -> None:
    from bot.keyboards import BTN_HIDE_ADMIN, BTN_MEMBERS, admin_reply_keyboard

    keyboard = admin_reply_keyboard()
    assert keyboard.is_persistent is False
    labels = [btn.text for row in keyboard.keyboard for btn in row]
    assert BTN_HIDE_ADMIN in labels
    assert BTN_MEMBERS in labels


def test_member_bottom_menu_keyboard_is_persistent() -> None:
    from bot.keyboards import BTN_ADMIN_PANEL, BTN_MEMBER_MENU, member_bottom_keyboard

    keyboard = member_bottom_keyboard()
    assert keyboard.is_persistent is True
    labels = [btn.text for row in keyboard.keyboard for btn in row]
    assert labels == [BTN_MEMBER_MENU]

    admin_kb = member_bottom_keyboard(include_admin=True)
    admin_labels = [btn.text for row in admin_kb.keyboard for btn in row]
    assert admin_labels == [BTN_MEMBER_MENU, BTN_ADMIN_PANEL]


@pytest.mark.asyncio
async def test_profile_keyboard_has_share_and_top_workers(tmp_path: Path) -> None:
    from bot.member_menu import profile_keyboard

    store = ApplicationStore(tmp_path / "apps.db")
    await store.connect()
    keyboard = await profile_keyboard(store, "https://t.me/share/url?url=x")
    labels = [btn.text for row in keyboard.inline_keyboard for btn in row]
    callbacks = [btn.callback_data for row in keyboard.inline_keyboard for btn in row]
    assert "🔗 Поделиться профилем" in labels
    assert "🏆 Топ-воркеры" in labels
    assert "member:top_workers" in callbacks
