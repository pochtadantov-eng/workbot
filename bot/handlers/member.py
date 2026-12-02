from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.config import Settings
from bot.content_format import answer_stage_messages, html_to_plain
from bot.db import ApplicationStore
from bot.filters import ButtonText
from bot.member_menu import (
    directions_keyboard,
    help_keyboard,
    member_reply_keyboard,
    profile_keyboard,
    profile_stage_messages,
    share_profile_url,
)

router = Router(name="member")


async def _bot_username(message: Message) -> str:
    if message.bot is None:
        return "GreenTM_bot"
    me = await message.bot.get_me()
    return me.username or "GreenTM_bot"


async def show_main_menu(message: Message, store: ApplicationStore) -> None:
    await answer_stage_messages(
        message,
        await store.list_stage_messages("main_menu"),
        reply_markup=await member_reply_keyboard(store),
    )


async def _require_member(
    message: Message,
    store: ApplicationStore,
    settings: Settings,
) -> bool:
    user = message.from_user
    if user is None:
        return False
    if settings.is_admin(user.id, user.username):
        # Admins keep admin keyboard; member buttons still work if they want.
        pass
    if not await store.is_accepted_member(user.id):
        return False
    return True


@router.message(ButtonText("btn_profile"))
async def open_profile(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member(message, store, settings):
        return
    await state.clear()
    user = message.from_user
    assert user is not None
    member = await store.get_member(user.id)
    if member is None:
        app = await store.get_application(user.id)
        nickname = (app.username if app and app.username else None) or (
            user.username or user.first_name or "member"
        )
        member = await store.ensure_member(user_id=user.id, nickname=nickname)

    username = await _bot_username(message)
    ref_link = f"https://t.me/{username}?start={member.ref_code}"
    await answer_stage_messages(
        message,
        await profile_stage_messages(store, member, username),
        reply_markup=await profile_keyboard(
            store, share_profile_url(ref_link, member.nickname)
        ),
    )


@router.message(ButtonText("btn_directions"))
async def open_directions(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member(message, store, settings):
        return
    await state.clear()
    await answer_stage_messages(
        message,
        await store.list_stage_messages("directions"),
        reply_markup=await directions_keyboard(store),
    )


@router.message(ButtonText("btn_help"))
async def open_help(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member(message, store, settings):
        return
    await state.clear()
    await answer_stage_messages(
        message,
        await store.list_stage_messages("help"),
        reply_markup=await help_keyboard(store),
    )


async def _link_keyboard(
    store: ApplicationStore, open_text: str, url: str
) -> InlineKeyboardMarkup:
    back = html_to_plain(await store.get_text("btn_back")).strip() or "⬅️ Назад"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=open_text, url=url)],
            [InlineKeyboardButton(text=back, callback_data="member:menu")],
        ]
    )


@router.message(ButtonText("btn_channel"))
async def open_channel(
    message: Message,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member(message, store, settings):
        return
    url = await store.get_link("channel")
    open_text = html_to_plain(await store.get_text("btn_open_channel")).strip()
    await message.answer(
        "📢 Канал команды:",
        reply_markup=await _link_keyboard(
            store, open_text or "Перейти в канал", url
        ),
    )


@router.message(ButtonText("btn_group"))
async def open_group(
    message: Message,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member(message, store, settings):
        return
    url = await store.get_link("group")
    open_text = html_to_plain(await store.get_text("btn_open_group")).strip()
    await message.answer(
        "👥 Группа команды:",
        reply_markup=await _link_keyboard(
            store, open_text or "Перейти в группу", url
        ),
    )


@router.callback_query(F.data == "member:menu")
async def back_to_menu(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    user = callback.from_user
    if user is None or not await store.is_accepted_member(user.id):
        if not (user and settings.is_admin(user.id, user.username)):
            await callback.answer("Нет доступа", show_alert=True)
            return
    await state.clear()
    await callback.answer()
    if callback.message:
        await show_main_menu(callback.message, store)
