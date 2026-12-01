from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import texts as default_texts
from bot.config import Settings
from bot.db import Application, ApplicationStore
from bot.keyboards import (
    admin_menu_keyboard,
    application_action_keyboard,
    applications_list_keyboard,
    cancel_edit_keyboard,
    texts_menu_keyboard,
)
from bot.states import AdminEdit

router = Router(name="admin")


def _format_app(app: Application) -> str:
    username = f"@{app.username}" if app.username else "—"
    status_map = {
        "pending": "⏳ ожидает",
        "accepted": "✅ принята",
        "rejected": "❌ отклонена",
    }
    status = status_map.get(app.status, app.status)
    return (
        f"Заявка #{app.user_id}\n"
        f"Статус: {status}\n"
        f"Имя: {app.full_name}\n"
        f"Username: {username}\n"
        f"Откуда узнали: {app.source}\n"
        f"Ответы:\n{app.answers}\n"
        f"Время: {app.created_at}"
    )


async def _ensure_admin(event_user, settings: Settings) -> bool:
    if event_user is None:
        return False
    return settings.is_admin(event_user.id, event_user.username)


async def _show_admin_home(
    target: Message,
    store: ApplicationStore,
    *,
    edit: bool = False,
) -> None:
    pending = await store.list_applications(status="pending")
    text = (
        "🛠 Админка GREEN PROJECT\n"
        "\n"
        f"Ожидают решения: {len(pending)}\n"
        "Выберите раздел:"
    )
    markup = admin_menu_keyboard(len(pending))
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.message(Command("admin"))
async def cmd_admin(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        await message.answer("Недостаточно прав.")
        return
    await state.clear()
    await _show_admin_home(message, store)


@router.callback_query(F.data == "admin:home")
async def admin_home(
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
        await _show_admin_home(callback.message, store, edit=True)


@router.callback_query(F.data.in_({"admin:apps:pending", "admin:apps:all"}))
async def admin_apps_list(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    only_pending = callback.data == "admin:apps:pending"
    apps = await store.list_applications(status="pending" if only_pending else None)
    await callback.answer()
    if not callback.message:
        return

    if not apps:
        title = "Нет заявок в ожидании." if only_pending else "Заявок пока нет."
        await callback.message.edit_text(
            title,
            reply_markup=admin_menu_keyboard(0),
        )
        return

    title = "📥 Заявки в ожидании:" if only_pending else "📋 Все заявки:"
    await callback.message.edit_text(
        title,
        reply_markup=applications_list_keyboard(apps),
    )


@router.callback_query(F.data.startswith("admin:app:"))
async def admin_app_view(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split(":")[-1])
    app = await store.get_application(user_id)
    await callback.answer()
    if not callback.message:
        return
    if app is None:
        await callback.message.edit_text("Заявка не найдена.")
        return

    await callback.message.edit_text(
        _format_app(app),
        reply_markup=application_action_keyboard(user_id),
    )


@router.callback_query(F.data.startswith("admin:accept:"))
async def admin_accept(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split(":")[-1])
    app = await store.set_status(user_id, "accepted")
    await callback.answer("Принято")
    if app and callback.bot:
        notice = await store.get_text("accepted")
        try:
            await callback.bot.send_message(user_id, notice)
        except Exception:
            pass
    if callback.message and app:
        await callback.message.edit_text(
            f"✅ Заявка принята\n\n{_format_app(app)}",
            reply_markup=application_action_keyboard(user_id),
        )


@router.callback_query(F.data.startswith("admin:reject:"))
async def admin_reject(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split(":")[-1])
    app = await store.set_status(user_id, "rejected")
    await callback.answer("Отклонено")
    if app and callback.bot:
        notice = await store.get_text("rejected")
        try:
            await callback.bot.send_message(user_id, notice)
        except Exception:
            pass
    if callback.message and app:
        await callback.message.edit_text(
            f"❌ Заявка отклонена\n\n{_format_app(app)}",
            reply_markup=application_action_keyboard(user_id),
        )


@router.callback_query(F.data.startswith("admin:delete:"))
async def admin_delete(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split(":")[-1])
    await store.delete_application(user_id)
    await callback.answer("Удалено")
    pending = await store.list_applications(status="pending")
    if callback.message:
        await callback.message.edit_text(
            f"🗑 Заявка {user_id} удалена.\nОжидают: {len(pending)}",
            reply_markup=admin_menu_keyboard(len(pending)),
        )


@router.callback_query(F.data == "admin:texts")
async def admin_texts(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            "📝 Выберите текст этапа.\n"
            "Можно менять формулировки и добавлять эмодзи 🙂🔥✨",
            reply_markup=texts_menu_keyboard(),
        )


@router.callback_query(F.data.startswith("admin:edit:"))
async def admin_edit_start(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return

    key = callback.data.split(":")[-1]
    if key not in default_texts.TEXT_KEYS:
        await callback.answer("Неизвестный ключ", show_alert=True)
        return

    title, _default = default_texts.TEXT_KEYS[key]
    current = await store.get_text(key)
    await state.set_state(AdminEdit.waiting_text)
    await state.update_data(edit_key=key)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            f"✏️ Редактирование: {title}\n"
            f"Ключ: {key}\n"
            "\n"
            "Текущий текст:\n"
            f"{current}\n"
            "\n"
            "Отправьте новый текст одним сообщением.\n"
            "Эмодзи поддерживаются.",
            reply_markup=cancel_edit_keyboard(),
        )


@router.message(AdminEdit.waiting_text, F.text)
async def admin_edit_save(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        await message.answer("Недостаточно прав.")
        return

    data = await state.get_data()
    key = str(data.get("edit_key", ""))
    if key not in default_texts.TEXT_KEYS:
        await state.clear()
        await message.answer("Сессия редактирования сброшена. Откройте /admin")
        return

    new_text = (message.text or "").strip()
    if not new_text:
        await message.answer("Текст пустой. Пришлите новый вариант.")
        return

    await store.set_text(key, new_text)
    await state.clear()
    title, _default = default_texts.TEXT_KEYS[key]
    await message.answer(
        f"✅ Сохранено: {title}\n\n{new_text}",
        reply_markup=texts_menu_keyboard(),
    )


@router.message(AdminEdit.waiting_text)
async def admin_edit_invalid(message: Message, settings: Settings) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await message.answer("Пришлите обычный текст (эмодзи можно).")
