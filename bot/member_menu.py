from __future__ import annotations

from urllib.parse import quote

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.content_format import StageContent, html_to_plain
from bot.db import ApplicationStore, Member
from bot.member_texts import (
    BTN_BACK,
    BTN_CHANNEL,
    BTN_DIRECTIONS,
    BTN_GROUP,
    BTN_HELP,
    BTN_PROFILE,
    BTN_SHARE_PROFILE,
    CONTACTS,
    DIRECTIONS,
)


def member_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_PROFILE), KeyboardButton(text=BTN_DIRECTIONS)],
            [KeyboardButton(text=BTN_HELP)],
            [KeyboardButton(text=BTN_CHANNEL), KeyboardButton(text=BTN_GROUP)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Главное меню GREEN PROJECT",
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=BTN_BACK, callback_data="member:menu")]
        ]
    )


def profile_keyboard(share_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=BTN_SHARE_PROFILE, url=share_url)],
            [InlineKeyboardButton(text=BTN_BACK, callback_data="member:menu")],
        ]
    )


async def directions_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, title in DIRECTIONS:
        url = await store.get_link(f"dir_{key}")
        rows.append([InlineKeyboardButton(text=title, url=url)])
    rows.append([InlineKeyboardButton(text=BTN_BACK, callback_data="member:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def help_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, title in CONTACTS:
        url = await store.get_link(f"contact_{key}")
        rows.append([InlineKeyboardButton(text=title, url=url)])
    rows.append([InlineKeyboardButton(text=BTN_BACK, callback_data="member:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def render_profile_text(template: str, member: Member, bot_username: str) -> str:
    ref_link = f"https://t.me/{bot_username}?start={member.ref_code}"
    return template.format(
        nickname=member.nickname,
        user_id=member.user_id,
        joined_at=member.joined_at,
        earned=f"{member.earned:.1f}",
        percent=f"{member.percent:.0f}",
        ref_link=ref_link,
    )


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
) -> list[StageContent]:
    messages = await store.list_stage_messages("profile")
    rendered: list[StageContent] = []
    for item in messages:
        rendered.append(
            StageContent(
                key=item.key,
                text=render_profile_text(item.text, member, bot_username),
                media_type=item.media_type,
                media_file_id=item.media_file_id,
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
