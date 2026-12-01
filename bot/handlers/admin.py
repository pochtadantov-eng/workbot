from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from html import escape

from bot import texts as default_texts
from bot.config import Settings
from bot.content_format import (
    answer_stage,
    extract_media,
    html_to_plain,
    message_to_html,
    send_stage,
)
from bot.db import Application, ApplicationStore
from bot.keyboards import (
    BTN_ADMIN_PANEL,
    BTN_ALL,
    BTN_PENDING,
    BTN_PREVIEW,
    BTN_TEXTS,
    admin_menu_keyboard,
    admin_reply_keyboard,
    application_action_keyboard,
    applications_list_keyboard,
    apply_keyboard,
    cancel_edit_keyboard,
    texts_menu_keyboard,
)
from bot.states import AdminEdit

router = Router(name="admin")

ADMIN_REPLY_BUTTONS = {
    BTN_ADMIN_PANEL,
    BTN_PENDING,
    BTN_ALL,
    BTN_TEXTS,
    BTN_PREVIEW,
}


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


async def _show_admin_home(target: Message, store: ApplicationStore) -> None:
    pending = await store.list_applications(status="pending")
    text = (
        "🛠 Админ-панель GREEN PROJECT\n"
        "\n"
        f"Ожидают решения: {len(pending)}\n"
        "\n"
        "Кнопки внизу экрана — только у тебя.\n"
        "Выберите раздел:"
    )
    await target.answer(
        text,
        reply_markup=admin_menu_keyboard(len(pending)),
    )
    # Keep persistent admin reply keyboard visible under the input.
    await target.answer(
        "👇 Панель всегда здесь:",
        reply_markup=admin_reply_keyboard(),
    )


async def _show_apps_list(message: Message, store: ApplicationStore, *, only_pending: bool) -> None:
    apps = await store.list_applications(status="pending" if only_pending else None)
    if not apps:
        title = "Нет заявок в ожидании." if only_pending else "Заявок пока нет."
        await message.answer(title, reply_markup=admin_menu_keyboard(0))
        return

    title = "📥 Заявки в ожидании:" if only_pending else "📋 Все заявки:"
    await message.answer(title, reply_markup=applications_list_keyboard(apps))


async def _show_texts_menu(message: Message) -> None:
    await message.answer(
        "📝 Выберите текст этапа.\n"
        "Можно менять формулировки и добавлять эмодзи 🙂🔥✨",
        reply_markup=texts_menu_keyboard(),
    )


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


@router.message(F.text == BTN_ADMIN_PANEL)
async def reply_admin_panel(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    await _show_admin_home(message, store)


@router.message(F.text == BTN_PENDING)
async def reply_pending(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    await _show_apps_list(message, store, only_pending=True)


@router.message(F.text == BTN_ALL)
async def reply_all(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    await _show_apps_list(message, store, only_pending=False)


@router.message(F.text == BTN_TEXTS)
async def reply_texts(
    message: Message,
    state: FSMContext,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    await _show_texts_menu(message)


@router.message(F.text == BTN_PREVIEW)
async def reply_preview(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    welcome = await store.get_stage("welcome")
    button = html_to_plain(await store.get_text("apply_button"))
    await message.answer("👁 Так видят пользователи на /start:")
    await answer_stage(message, welcome, reply_markup=apply_keyboard(button))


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
        pending = await store.list_applications(status="pending")
        await callback.message.edit_text(
            "🛠 Админ-панель GREEN PROJECT\n"
            "\n"
            f"Ожидают решения: {len(pending)}\n"
            "Выберите раздел:",
            reply_markup=admin_menu_keyboard(len(pending)),
        )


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
        try:
            await send_stage(callback.bot, user_id, await store.get_stage("accepted"))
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
        try:
            await send_stage(callback.bot, user_id, await store.get_stage("rejected"))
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
            "Можно текст, эмодзи, а также фото+текст или GIF+текст.",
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
    current = await store.get_stage(key)
    await state.set_state(AdminEdit.waiting_text)
    await state.update_data(edit_key=key)
    await callback.answer()
    if callback.message:
        media_hint = (
            "Сейчас есть медиа (фото/GIF).\n"
            if current.has_media
            else ""
        )
        await callback.message.edit_text(
            f"✏️ Редактирование: {title}\n"
            f"Ключ: {key}\n\n"
            f"{media_hint}"
            "Пришлите новый вариант одним сообщением:\n"
            "• только текст\n"
            "• фото + подпись\n"
            "• GIF + подпись\n"
            "Эмодзи тоже можно.",
            reply_markup=cancel_edit_keyboard(),
        )
        await answer_stage(callback.message, current)


async def _save_stage_from_message(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    *,
    with_media: bool,
) -> None:
    data = await state.get_data()
    key = str(data.get("edit_key", ""))
    if key not in default_texts.TEXT_KEYS:
        await state.clear()
        await message.answer(
            "Сессия редактирования сброшена.",
            reply_markup=admin_reply_keyboard(),
        )
        return

    if key == "apply_button" and with_media:
        await message.answer("Для кнопки нужен только текст, без фото/GIF.")
        return

    html_value = message_to_html(message)
    media_type, media_file_id = extract_media(message) if with_media else (None, None)

    if with_media and not media_file_id:
        await message.answer("Не удалось прочитать фото/GIF. Попробуйте ещё раз.")
        return

    if not html_value and not media_file_id:
        await message.answer("Пришлите текст или фото/GIF с подписью.")
        return

    if not html_value:
        # Media without caption: keep previous text if any.
        html_value = (await store.get_stage(key)).text

    if with_media:
        content = await store.set_stage(
            key,
            html_value,
            media_type=media_type,
            media_file_id=media_file_id,
        )
    else:
        content = await store.set_stage(key, html_value, clear_media=True)

    await state.clear()
    title, _default = default_texts.TEXT_KEYS[key]
    await message.answer(
        f"✅ Сохранено: {escape(title)}",
        reply_markup=texts_menu_keyboard(),
    )
    await answer_stage(message, content)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.message(AdminEdit.waiting_text, F.text)
async def admin_edit_save_text(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        await message.answer("Недостаточно прав.")
        return

    # If admin pressed a panel button while editing, cancel edit and open that section.
    plain = (message.text or "").strip()
    if plain in ADMIN_REPLY_BUTTONS:
        await state.clear()
        if plain == BTN_ADMIN_PANEL:
            await _show_admin_home(message, store)
        elif plain == BTN_PENDING:
            await _show_apps_list(message, store, only_pending=True)
        elif plain == BTN_ALL:
            await _show_apps_list(message, store, only_pending=False)
        elif plain == BTN_TEXTS:
            await _show_texts_menu(message)
        elif plain == BTN_PREVIEW:
            welcome = await store.get_stage("welcome")
            button = html_to_plain(await store.get_text("apply_button"))
            await message.answer("👁 Так видят пользователи на /start:")
            await answer_stage(message, welcome, reply_markup=apply_keyboard(button))
        return

    await _save_stage_from_message(message, state, store, with_media=False)


@router.message(AdminEdit.waiting_text, F.photo | F.animation | F.document)
async def admin_edit_save_media(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        await message.answer("Недостаточно прав.")
        return
    await _save_stage_from_message(message, state, store, with_media=True)


@router.message(AdminEdit.waiting_text)
async def admin_edit_invalid(message: Message, settings: Settings) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await message.answer("Пришлите текст, фото+текст или GIF+текст.")
