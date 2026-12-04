from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardMarkup, Message

from bot.config import Settings
from bot.content_format import answer_stage_messages, html_to_plain
from bot.db import ApplicationStore
from bot.filters import ButtonText
from bot.keyboards import BTN_MEMBER_MENU, member_bottom_keyboard
from bot.member_menu import (
    directions_keyboard,
    help_keyboard,
    member_menu_keyboard,
    profile_keyboard,
    profile_stage_messages,
    share_profile_url,
    top_workers_keyboard,
)
from bot.profile_card import (
    download_user_avatar,
    load_profile_background,
    render_profile_card,
)

router = Router(name="member")


async def _bot_username_from_message(message: Message) -> str:
    if message.bot is None:
        return "GreenTM_bot"
    me = await message.bot.get_me()
    return me.username or "GreenTM_bot"


async def _bot_username_from_callback(callback: CallbackQuery) -> str:
    if callback.bot is None:
        return "GreenTM_bot"
    me = await callback.bot.get_me()
    return me.username or "GreenTM_bot"


async def _menu_reply_label(store: ApplicationStore) -> str:
    label = html_to_plain(await store.get_text("btn_menu")).strip()
    return label or BTN_MEMBER_MENU


async def show_main_menu(
    message: Message,
    store: ApplicationStore,
    *,
    clear_reply_keyboard: bool = False,
    settings: Settings | None = None,
) -> None:
    del clear_reply_keyboard  # kept for call-site compatibility
    user = message.from_user
    include_admin = bool(
        settings
        and user
        and settings.is_admin(user.id, user.username)
    )
    tip = (
        "📌 Внизу: «Меню» и «Админ панель»."
        if include_admin
        else "📌 Кнопка «Меню» внизу всегда открывает ворк-меню."
    )
    await message.answer(
        tip,
        reply_markup=member_bottom_keyboard(
            await _menu_reply_label(store),
            include_admin=include_admin,
        ),
    )
    await answer_stage_messages(
        message,
        await store.list_stage_messages("main_menu"),
        reply_markup=await member_menu_keyboard(store),
    )


async def _require_member_user(
    user,
    store: ApplicationStore,
    settings: Settings,
) -> bool:
    if user is None:
        return False
    if await store.is_accepted_member(user.id):
        return True
    if settings.is_admin(user.id, user.username):
        return True
    return False


async def _ensure_member_record(user, store: ApplicationStore):
    member = await store.get_member(user.id)
    if member is not None:
        return member
    app = await store.get_application(user.id)
    nickname = (app.username if app and app.username else None) or (
        user.username or user.first_name or "member"
    )
    return await store.ensure_member(user_id=user.id, nickname=nickname)


async def _link_keyboard(
    store: ApplicationStore, open_text: str, url: str
) -> InlineKeyboardMarkup:
    from bot.button_utils import inline_button
    from bot.content_format import parse_button_label

    open_label = parse_button_label(open_text)
    back = parse_button_label(await store.get_text("btn_back"))
    if back.text == "•":
        back = parse_button_label("⬅️ Назад")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [inline_button(open_label, url=url)],
            [inline_button(back, callback_data="member:menu")],
        ]
    )


@router.callback_query(F.data == "member:profile")
async def open_profile(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    user = callback.from_user
    if not await _require_member_user(user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if not callback.message:
        return

    assert user is not None
    member = await _ensure_member_record(user, store)
    username = await _bot_username_from_callback(callback)
    ref_link = f"https://t.me/{username}?start={member.ref_code}"
    topups = await store.list_topups(member.user_id)

    avatar = None
    background = None
    if callback.bot is not None:
        avatar = await download_user_avatar(callback.bot, member.user_id)
        background = await load_profile_background(callback.bot, store)
    card_bytes = render_profile_card(
        member,
        avatar_bytes=avatar,
        topups=topups,
        background_bytes=background,
    )
    photo = BufferedInputFile(card_bytes, filename=f"profile_{member.user_id}.jpg")

    messages = await profile_stage_messages(
        store, member, username, topups=topups
    )
    caption = (messages[0].text if messages else "")[:1024]
    await callback.message.answer_photo(
        photo,
        caption=caption,
        parse_mode="HTML",
        reply_markup=await profile_keyboard(
            store, share_profile_url(ref_link, member.nickname)
        ),
    )
    # Extra profile stage texts (if admin added more than one), without media.
    if len(messages) > 1:
        await answer_stage_messages(callback.message, messages[1:])


@router.callback_query(F.data == "member:directions")
async def open_directions(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await answer_stage_messages(
            callback.message,
            await store.list_stage_messages("directions"),
            reply_markup=await directions_keyboard(store),
        )


@router.callback_query(F.data == "member:help")
async def open_help(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await answer_stage_messages(
            callback.message,
            await store.list_stage_messages("help"),
            reply_markup=await help_keyboard(store),
        )


@router.callback_query(F.data == "member:channel")
async def open_channel(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await callback.answer()
    if not callback.message:
        return
    url = await store.get_link("channel")
    open_text = await store.get_text("btn_open_channel")
    await callback.message.answer(
        "📢 Канал команды:",
        reply_markup=await _link_keyboard(
            store, open_text or "Перейти в канал", url
        ),
    )


@router.callback_query(F.data == "member:group")
async def open_group(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await callback.answer()
    if not callback.message:
        return
    url = await store.get_link("group")
    open_text = await store.get_text("btn_open_group")
    await callback.message.answer(
        "👥 Группа команды:",
        reply_markup=await _link_keyboard(
            store, open_text or "Перейти в группу", url
        ),
    )


@router.callback_query(F.data == "member:top_workers")
async def open_top_workers(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await callback.answer()
    if not callback.message:
        return
    await answer_stage_messages(
        callback.message,
        await store.list_stage_messages("top_workers"),
        reply_markup=await top_workers_keyboard(store),
    )


@router.callback_query(F.data == "member:menu")
async def back_to_menu(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _require_member_user(callback.from_user, store, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await show_main_menu(callback.message, store, settings=settings)


@router.message(ButtonText("btn_menu"))
@router.message(F.text == BTN_MEMBER_MENU)
async def reply_open_menu(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    """Reply-keyboard «Меню» (four-dot keyboard) — reopens work menu."""
    user = message.from_user
    if not await _require_member_user(user, store, settings):
        return
    await state.clear()
    await show_main_menu(message, store, settings=settings)
