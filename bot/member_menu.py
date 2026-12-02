from __future__ import annotations

from urllib.parse import quote

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.content_format import StageContent, html_to_plain
from bot.db import ApplicationStore, Member
from bot.member_texts import CONTACTS, DIRECTIONS


async def _button_label(store: ApplicationStore, key: str) -> str:
    return html_to_plain(await store.get_text(key)).strip() or key


async def member_menu_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    """Inline buttons under the main-menu message (not a bottom reply keyboard)."""
    profile = await _button_label(store, "btn_profile")
    directions = await _button_label(store, "btn_directions")
    help_btn = await _button_label(store, "btn_help")
    channel = await _button_label(store, "btn_channel")
    group = await _button_label(store, "btn_group")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=profile[:64], callback_data="member:profile"),
                InlineKeyboardButton(
                    text=directions[:64], callback_data="member:directions"
                ),
            ],
            [InlineKeyboardButton(text=help_btn[:64], callback_data="member:help")],
            [
                InlineKeyboardButton(text=channel[:64], callback_data="member:channel"),
                InlineKeyboardButton(text=group[:64], callback_data="member:group"),
            ],
        ]
    )


# Backwards-compatible alias used by older imports/tests.
member_reply_keyboard = member_menu_keyboard


async def back_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    back = await _button_label(store, "btn_back")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=back[:64], callback_data="member:menu")]
        ]
    )


async def profile_keyboard(
    store: ApplicationStore, share_url: str
) -> InlineKeyboardMarkup:
    share = await _button_label(store, "btn_share_profile")
    back = await _button_label(store, "btn_back")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=share[:64], url=share_url)],
            [InlineKeyboardButton(text=back[:64], callback_data="member:menu")],
        ]
    )


async def directions_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, _title in DIRECTIONS:
        title = await _button_label(store, f"btn_dir_{key}")
        url = await store.get_link(f"dir_{key}")
        rows.append([InlineKeyboardButton(text=title[:64], url=url)])
    back = await _button_label(store, "btn_back")
    rows.append([InlineKeyboardButton(text=back[:64], callback_data="member:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def help_keyboard(store: ApplicationStore) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key, _title in CONTACTS:
        title = await _button_label(store, f"btn_contact_{key}")
        url = await store.get_link(f"contact_{key}")
        rows.append([InlineKeyboardButton(text=title[:64], url=url)])
    back = await _button_label(store, "btn_back")
    rows.append([InlineKeyboardButton(text=back[:64], callback_data="member:menu")])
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
