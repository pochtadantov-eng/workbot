from __future__ import annotations

from urllib.parse import quote

from aiogram.types import InlineKeyboardMarkup

from bot.button_utils import inline_button
from bot.content_format import StageContent, html_to_plain, parse_button_label
from bot.db import ApplicationStore, Member, TopUp
from bot.member_texts import CONTACTS, DIRECTIONS


async def _label(store: ApplicationStore, key: str):
    return parse_button_label(await store.get_text(key))


async def member_menu_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    """Inline work-menu under the message. «Меню» lives only on the reply keyboard."""
    profile = await _label(store, "btn_profile")
    directions = await _label(store, "btn_directions")
    help_btn = await _label(store, "btn_help")
    channel = await _label(store, "btn_channel")
    group = await _label(store, "btn_group")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                inline_button(profile, callback_data="member:profile"),
                inline_button(directions, callback_data="member:directions"),
            ],
            [inline_button(help_btn, callback_data="member:help")],
            [
                inline_button(channel, callback_data="member:channel"),
                inline_button(group, callback_data="member:group"),
            ],
        ]
    )


# Backwards-compatible alias used by older imports/tests.
member_reply_keyboard = member_menu_keyboard


async def back_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    back = await _label(store, "btn_back")
    return InlineKeyboardMarkup(
        inline_keyboard=[[inline_button(back, callback_data="member:menu")]]
    )


async def profile_keyboard(
    store: ApplicationStore, share_url: str
) -> InlineKeyboardMarkup:
    share = await _label(store, "btn_share_profile")
    top_workers = await _label(store, "btn_top_workers")
    back = await _label(store, "btn_back")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [inline_button(share, url=share_url)],
            [inline_button(top_workers, callback_data="member:top_workers")],
            [inline_button(back, callback_data="member:menu")],
        ]
    )


async def top_workers_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    back = await _label(store, "btn_back")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [inline_button(back, callback_data="member:profile")],
        ]
    )


async def directions_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows = []
    for key, _title in DIRECTIONS:
        title = await _label(store, f"btn_dir_{key}")
        url = await store.get_link(f"dir_{key}")
        rows.append([inline_button(title, url=url)])
    back = await _label(store, "btn_back")
    rows.append([inline_button(back, callback_data="member:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def help_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows = []
    for key, _title in CONTACTS:
        title = await _label(store, f"btn_contact_{key}")
        url = await store.get_link(f"contact_{key}")
        rows.append([inline_button(title, url=url)])
    back = await _label(store, "btn_back")
    rows.append([inline_button(back, callback_data="member:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_topups_text(topups: list[TopUp]) -> str:
    if not topups:
        return "пока нет"
    lines = [f"• {item.title} — {item.amount:.1f}$ ({item.created_at})" for item in topups]
    return "\n".join(lines)


def render_profile_text(
    template: str,
    member: Member,
    bot_username: str,
    *,
    topups: list[TopUp] | None = None,
) -> str:
    ref_link = f"https://t.me/{bot_username}?start={member.ref_code}"
    values = {
        "nickname": member.nickname,
        "user_id": member.user_id,
        "joined_at": member.joined_at,
        "earned": f"{member.earned:.1f}",
        "percent": f"{member.percent:.0f}",
        "topups": format_topups_text(topups or []),
        "ref_link": ref_link,
    }
    try:
        return template.format(**values)
    except KeyError:
        # Older custom templates may omit newer placeholders.
        safe = template
        for key, value in values.items():
            safe = safe.replace("{" + key + "}", str(value))
        return safe


def share_profile_url(ref_link: str, nickname: str) -> str:
    text = f"Присоединяйся в GREEN PROJECT вместе со мной ({nickname})"
    return (
        "https://t.me/share/url?url="
        + quote(ref_link, safe="")
        + "&text="
        + quote(text, safe="")
    )


async def profile_stage_messages(
    store: ApplicationStore,
    member: Member,
    bot_username: str,
    *,
    topups: list[TopUp] | None = None,
) -> list[StageContent]:
    if topups is None:
        topups = await store.list_topups(member.user_id)
    messages = await store.list_stage_messages("profile")
    rendered: list[StageContent] = []
    for item in messages:
        rendered.append(
            StageContent(
                key=item.key,
                # Dynamic profile card owns the photo; keep only caption/text here.
                text=render_profile_text(
                    item.text, member, bot_username, topups=topups
                ),
                media_type=None,
                media_file_id=None,
                message_id=item.message_id,
                position=item.position,
                delay_after_sec=item.delay_after_sec,
            )
        )
    return rendered


def nickname_from_application(full_name: str, username: str | None) -> str:
    if username:
        return username
    cleaned = html_to_plain(full_name).strip()
    return cleaned or "member"
