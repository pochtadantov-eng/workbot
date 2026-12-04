from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Settings
from bot.db import ApplicationStore, Member
from bot.keyboards import (
    BTN_MEMBERS,
    admin_reply_keyboard,
    cancel_edit_keyboard,
    member_manage_keyboard,
    members_list_keyboard,
    topups_manage_keyboard,
)
from bot.states import AdminMemberEdit

router = Router(name="admin_members")


async def _ensure_admin(event_user, settings: Settings) -> bool:
    if event_user is None:
        return False
    return settings.is_admin(event_user.id, event_user.username)


def _format_member(member: Member, *, topups_count: int = 0) -> str:
    return (
        f"👤 {member.nickname}\n"
        f"ID: {member.user_id}\n"
        f"Вход: {member.joined_at}\n"
        f"Заработано: {member.earned:.1f}$\n"
        f"Процент: {member.percent:.0f}%\n"
        f"Пополнений ворка: {topups_count}"
    )


async def show_members_home(message: Message, store: ApplicationStore) -> None:
    members = await store.list_members()
    if not members:
        await message.answer(
            "👥 Участников пока нет.\n"
            "Сначала прими заявку — человек появится здесь.",
            reply_markup=members_list_keyboard([]),
        )
        return
    await message.answer(
        "👥 Участники — баланс и пополнения ворка.\n"
        "Выбери человека или найди по ID / @username:",
        reply_markup=members_list_keyboard(members),
    )


async def show_member_card(
    target: Message, store: ApplicationStore, user_id: int
) -> None:
    member = await store.get_member(user_id)
    if member is None:
        await target.answer("Участник не найден.")
        return
    topups = await store.list_topups(user_id)
    await target.answer(
        _format_member(member, topups_count=len(topups)),
        reply_markup=member_manage_keyboard(user_id),
    )


@router.message(F.text == BTN_MEMBERS)
async def reply_members(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    await show_members_home(message, store)


@router.callback_query(F.data == "admin:members")
async def admin_members(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await show_members_home(callback.message, store)


@router.callback_query(F.data == "admin:member:find")
async def admin_member_find(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(AdminMemberEdit.waiting_member)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "🔎 Пришли ID пользователя или @username "
            "(можно своего — чтобы выставить себе баланс).",
            reply_markup=cancel_edit_keyboard("admin:members"),
        )


@router.callback_query(F.data.startswith("admin:member:"))
async def admin_member_open(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    suffix = callback.data.split(":")[-1]
    if suffix == "find":
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await show_member_card(callback.message, store, int(suffix))


@router.message(AdminMemberEdit.waiting_member, F.text)
async def admin_member_resolve(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    query = (message.text or "").strip()
    member = await store.find_member(query)
    if member is None and message.from_user and query in {"я", "me", "сам"}:
        member = await store.get_member(message.from_user.id)
        if member is None:
            nickname = message.from_user.username or message.from_user.first_name or "admin"
            member = await store.ensure_member(
                user_id=message.from_user.id, nickname=nickname
            )
    if member is None and message.from_user and query.isdigit():
        # Allow creating/editing admin self or accepted users by ensuring row.
        user_id = int(query)
        app = await store.get_application(user_id)
        if app and app.status == "accepted":
            member = await store.ensure_member(
                user_id=user_id,
                nickname=app.username or app.full_name or str(user_id),
            )
        elif settings.is_admin(user_id, None) or (
            message.from_user and user_id == message.from_user.id
        ):
            nickname = (
                message.from_user.username
                if message.from_user and user_id == message.from_user.id
                else str(user_id)
            )
            member = await store.ensure_member(user_id=user_id, nickname=nickname or "admin")

    if member is None:
        await message.answer(
            "Не нашёл участника. Пришли числовой ID или @username.",
            reply_markup=cancel_edit_keyboard("admin:members"),
        )
        return

    await state.clear()
    await show_member_card(message, store, member.user_id)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.callback_query(F.data.startswith("admin:memearn:"))
async def admin_member_earn_start(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":")[-1])
    member = await store.get_member(user_id)
    if member is None:
        await callback.answer("Не найден", show_alert=True)
        return
    await state.set_state(AdminMemberEdit.waiting_earned)
    await state.update_data(edit_member_id=user_id)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"💵 Сколько заработано у {member.nickname}?\n"
            f"Сейчас: {member.earned:.1f}$\n"
            "Пришли число, например: 125.5",
            reply_markup=cancel_edit_keyboard(f"admin:member:{user_id}"),
        )


@router.message(AdminMemberEdit.waiting_earned, F.text)
async def admin_member_earn_save(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    raw = (message.text or "").strip().replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        await message.answer("Нужно число, например 125.5")
        return
    data = await state.get_data()
    user_id = int(data.get("edit_member_id") or 0)
    member = await store.set_member_earned(user_id, value)
    await state.clear()
    if member is None:
        await message.answer("Участник не найден.")
        return
    await message.answer(f"✅ Заработано сохранено: {member.earned:.1f}$")
    await show_member_card(message, store, user_id)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.callback_query(F.data.startswith("admin:mempct:"))
async def admin_member_percent_start(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":")[-1])
    member = await store.get_member(user_id)
    if member is None:
        await callback.answer("Не найден", show_alert=True)
        return
    await state.set_state(AdminMemberEdit.waiting_percent)
    await state.update_data(edit_member_id=user_id)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"📈 Какой процент у {member.nickname}?\n"
            f"Сейчас: {member.percent:.0f}%\n"
            "Пришли число 0–100, например: 70",
            reply_markup=cancel_edit_keyboard(f"admin:member:{user_id}"),
        )


@router.message(AdminMemberEdit.waiting_percent, F.text)
async def admin_member_percent_save(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    raw = (message.text or "").strip().replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        await message.answer("Нужно число, например 70")
        return
    data = await state.get_data()
    user_id = int(data.get("edit_member_id") or 0)
    member = await store.set_member_percent(user_id, value)
    await state.clear()
    if member is None:
        await message.answer("Участник не найден.")
        return
    await message.answer(f"✅ Процент сохранён: {member.percent:.0f}%")
    await show_member_card(message, store, user_id)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.callback_query(F.data.startswith("admin:memtopup:"))
async def admin_member_topup_start(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":")[-1])
    member = await store.get_member(user_id)
    if member is None:
        await callback.answer("Не найден", show_alert=True)
        return
    await state.set_state(AdminMemberEdit.waiting_topup)
    await state.update_data(edit_member_id=user_id)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"➕ Пополнение ворка для {member.nickname}\n"
            "Формат:\n"
            "<code>Название | сумма</code>\n"
            "Пример: <code>Heleket | 15.5</code>",
            parse_mode="HTML",
            reply_markup=cancel_edit_keyboard(f"admin:member:{user_id}"),
        )


@router.message(AdminMemberEdit.waiting_topup, F.text)
async def admin_member_topup_save(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    raw = (message.text or "").strip()
    title = "Ворк"
    amount_raw = raw
    if "|" in raw:
        left, right = raw.split("|", 1)
        title = left.strip() or "Ворк"
        amount_raw = right.strip()
    else:
        match = re.match(r"^(.*?)([\d]+([.,]\d+)?)\s*$", raw)
        if match and match.group(1).strip():
            title = match.group(1).strip()
            amount_raw = match.group(2)
    amount_raw = amount_raw.replace(",", ".")
    try:
        amount = float(amount_raw)
    except ValueError:
        await message.answer("Не понял сумму. Пример: Heleket | 15.5")
        return

    data = await state.get_data()
    user_id = int(data.get("edit_member_id") or 0)
    if await store.get_member(user_id) is None:
        await state.clear()
        await message.answer("Участник не найден.")
        return

    topup = await store.add_topup(user_id, title=title, amount=amount)
    await state.clear()
    await message.answer(
        f"✅ Пополнение сохранено:\n{topup.title} — {topup.amount:.1f}$"
    )
    await show_member_card(message, store, user_id)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.callback_query(F.data.startswith("admin:memtops:"))
async def admin_member_topups_list(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":")[-1])
    member = await store.get_member(user_id)
    if member is None:
        await callback.answer("Не найден", show_alert=True)
        return
    topups = await store.list_topups(user_id)
    await callback.answer()
    if not callback.message:
        return
    if not topups:
        await callback.message.answer(
            f"💳 У {member.nickname} пока нет пополнений.",
            reply_markup=topups_manage_keyboard(user_id, []),
        )
        return
    lines = [
        f"#{item.id} {item.title} — {item.amount:.1f}$ ({item.created_at})"
        for item in topups
    ]
    await callback.message.answer(
        "💳 Пополнения ворка:\n"
        + "\n".join(lines)
        + "\n\nНажми на запись, чтобы удалить:",
        reply_markup=topups_manage_keyboard(user_id, topups),
    )


@router.callback_query(F.data.startswith("admin:deltop:"))
async def admin_member_topup_delete(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    topup_id = int(callback.data.split(":")[-1])
    user_id = await store.delete_topup(topup_id)
    if user_id is None:
        await callback.answer("Уже удалено", show_alert=True)
        return
    await callback.answer("Удалено")
    if callback.message:
        await callback.message.answer("🗑 Пополнение удалено.")
        topups = await store.list_topups(user_id)
        await callback.message.answer(
            "💳 Актуальный список:",
            reply_markup=topups_manage_keyboard(user_id, topups),
        )
