from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import texts as default_texts
from bot.config import Settings
from bot.content_format import (
    answer_stage,
    answer_stage_messages,
    extract_media,
    html_to_plain,
    message_to_html,
    parse_button_label,
    send_stage_messages,
)
from bot.db import Application, ApplicationStore
from bot.member_menu import member_menu_keyboard, nickname_from_application
from bot.member_texts import BTN_MENU
from bot.texts import is_button_key
from bot.handlers.admin_members import show_members_home
from bot.keyboards import (
    BTN_ADMIN_PANEL,
    BTN_ALL,
    BTN_HIDE_ADMIN,
    BTN_MEMBERS,
    BTN_PENDING,
    BTN_PREVIEW,
    BTN_TEXTS,
    admin_menu_keyboard,
    admin_reply_keyboard,
    application_action_keyboard,
    applications_list_keyboard,
    apply_keyboard,
    cancel_edit_keyboard,
    member_bottom_keyboard,
    remove_reply_keyboard,
    stage_message_actions_keyboard,
    stage_messages_keyboard,
    texts_menu_keyboard,
)
from bot.states import AdminEdit

router = Router(name="admin")

ADMIN_REPLY_BUTTONS = {
    BTN_ADMIN_PANEL,
    BTN_PENDING,
    BTN_ALL,
    BTN_TEXTS,
    BTN_MEMBERS,
    BTN_PREVIEW,
    BTN_HIDE_ADMIN,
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
        f"Ответы:\n{app.answers}\n"
        f"Время: {app.created_at}"
    )


async def _ensure_admin(event_user, settings: Settings) -> bool:
    if event_user is None:
        return False
    return settings.is_admin(event_user.id, event_user.username)


async def _dispatch_admin_reply_button(
    message: Message, store: ApplicationStore, plain: str
) -> None:
    if plain == BTN_ADMIN_PANEL:
        await _show_admin_home(message, store)
    elif plain == BTN_PENDING:
        await _show_apps_list(message, store, only_pending=True)
    elif plain == BTN_ALL:
        await _show_apps_list(message, store, only_pending=False)
    elif plain == BTN_TEXTS:
        await _show_texts_menu(message)
    elif plain == BTN_MEMBERS:
        await show_members_home(message, store)
    elif plain == BTN_PREVIEW:
        welcome = await store.list_stage_messages("welcome")
        button = await store.get_text("apply_button")
        await message.answer("👁 Так видят пользователи на /start:")
        await answer_stage_messages(
            message, welcome, reply_markup=apply_keyboard(button)
        )
    elif plain == BTN_HIDE_ADMIN:
        from bot.member_texts import BTN_MENU

        menu_label = html_to_plain(await store.get_text("btn_menu")).strip() or BTN_MENU
        await message.answer(
            "🙈 Полная панель скрыта.\n"
            "Внизу остались «Меню» и «Админ панель».\n"
            "Полную панель: /admin",
            reply_markup=member_bottom_keyboard(menu_label, include_admin=True),
        )


async def _show_admin_home(target: Message, store: ApplicationStore) -> None:
    pending = await store.list_applications(status="pending")
    text = (
        "🛠 Админ-панель GREEN PROJECT\n"
        "\n"
        f"Ожидают решения: {len(pending)}\n"
        "\n"
        "Кнопки внизу — только у тебя.\n"
        "Можно свернуть иконкой клавиатуры или «🙈 Скрыть панель».\n"
        "Вернуть: /admin\n"
        "\n"
        "Выберите раздел:"
    )
    await target.answer(text, reply_markup=admin_menu_keyboard(len(pending)))
    await target.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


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
        "📝 Выберите этап или кнопку.\n"
        "В текстовых этапах можно несколько сообщений подряд "
        "(текст / фото / GIF).\n"
        "В пунктах «Кнопка: …» меняется подпись и эмодзи на кнопке.",
        reply_markup=texts_menu_keyboard(),
    )


async def _show_stage_editor(message: Message, store: ApplicationStore, key: str) -> None:
    title, _default = default_texts.TEXT_KEYS[key]
    messages = await store.list_stage_messages(key)
    if is_button_key(key):
        current = html_to_plain(messages[0].text).strip() if messages else ""
        await message.answer(
            f"✏️ {title}\n"
            f"Сейчас: {current or '—'}\n"
            "\n"
            "Нажмите на сообщение ниже → «Заменить», "
            "чтобы поменять эмодзи/текст кнопки.",
            reply_markup=stage_messages_keyboard(key, messages),
        )
        if messages:
            await answer_stage(message, messages[0])
        return

    await message.answer(
        f"✏️ Этап: {title}\n"
        f"Сообщений: {len(messages)}\n"
        "\n"
        "Можно добавить несколько сообщений — бот отправит их по порядку.",
        reply_markup=stage_messages_keyboard(key, messages),
    )
    if messages:
        await message.answer("Сейчас этап выглядит так:")
        await answer_stage_messages(message, messages)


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


@router.message(F.text == BTN_HIDE_ADMIN)
async def reply_hide_admin(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await state.clear()
    from bot.member_texts import BTN_MENU

    menu_label = html_to_plain(await store.get_text("btn_menu")).strip() or BTN_MENU
    await message.answer(
        "🙈 Полная панель скрыта.\n"
        "Внизу остались «Меню» и «Админ панель».\n"
        "Полную панель: /admin",
        reply_markup=member_bottom_keyboard(menu_label, include_admin=True),
    )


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
    welcome = await store.list_stage_messages("welcome")
    button = await store.get_text("apply_button")
    await message.answer("👁 Так видят пользователи на /start:")
    await answer_stage_messages(
        message, welcome, reply_markup=apply_keyboard(button)
    )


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
        nickname = nickname_from_application(app.full_name, app.username)
        try:
            await store.ensure_member(user_id=user_id, nickname=nickname)
            await send_stage_messages(
                callback.bot,
                user_id,
                await store.list_stage_messages("accepted"),
            )
            menu_label = html_to_plain(await store.get_text("btn_menu")).strip() or BTN_MENU
            await callback.bot.send_message(
                user_id,
                "📌 Кнопка «Меню» внизу всегда открывает ворк-меню.",
                reply_markup=member_bottom_keyboard(menu_label),
            )
            await send_stage_messages(
                callback.bot,
                user_id,
                await store.list_stage_messages("main_menu"),
                reply_markup=await member_menu_keyboard(store),
            )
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
            await send_stage_messages(
                callback.bot,
                user_id,
                await store.list_stage_messages("rejected"),
            )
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
            "📝 Выберите этап или кнопку.\n"
            "В текстовых этапах — несколько сообщений подряд.\n"
            "В пунктах «Кнопка: …» меняется эмодзи/подпись.",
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

    await state.clear()
    await callback.answer()
    if callback.message:
        title, _default = default_texts.TEXT_KEYS[key]
        messages = await store.list_stage_messages(key)
        if is_button_key(key):
            current = html_to_plain(messages[0].text).strip() if messages else ""
            await callback.message.edit_text(
                f"✏️ {title}\n"
                f"Сейчас: {current or '—'}\n"
                "\n"
                "Нажмите на сообщение → «Заменить», "
                "чтобы поменять эмодзи/текст кнопки.",
                reply_markup=stage_messages_keyboard(key, messages),
            )
            return
        await callback.message.edit_text(
            f"✏️ Этап: {title}\n"
            f"Сообщений: {len(messages)}\n"
            "\n"
            "Добавляйте несколько сообщений — бот отправит их по порядку.",
            reply_markup=stage_messages_keyboard(key, messages),
        )


@router.callback_query(F.data.startswith("admin:preview:"))
async def admin_preview_stage(
    callback: CallbackQuery,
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
    await callback.answer()
    if callback.message:
        await callback.message.answer("👁 Превью этапа:")
        await answer_stage_messages(
            callback.message, await store.list_stage_messages(key)
        )


@router.callback_query(F.data.startswith("admin:add:"))
async def admin_add_message(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    key = callback.data.split(":")[-1]
    if key not in default_texts.TEXT_KEYS:
        await callback.answer("Неизвестный ключ", show_alert=True)
        return
    if is_button_key(key):
        await callback.answer("Для кнопки только одно текстовое сообщение", show_alert=True)
        return

    await state.set_state(AdminEdit.waiting_text)
    await state.update_data(edit_mode="add", edit_key=key, edit_message_id=None)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "➕ Пришлите новое сообщение для этапа:\n"
            "текст, фото+текст или GIF+текст.",
            reply_markup=cancel_edit_keyboard(f"admin:edit:{key}"),
        )


@router.callback_query(F.data.startswith("admin:msg:"))
async def admin_message_view(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    message_id = int(callback.data.split(":")[-1])
    content = await store.get_stage_message(message_id)
    await callback.answer()
    if not callback.message or content is None:
        return
    stage_messages = await store.list_stage_messages(content.key)
    is_last = (
        not stage_messages
        or stage_messages[-1].message_id == content.message_id
    )
    show_delay = (not is_button_key(content.key)) and (not is_last)
    await callback.message.answer(
        f"Сообщение #{content.position + 1} этапа «{content.key}»\n"
        f"Пауза после него: {content.delay_after_sec}с",
        reply_markup=stage_message_actions_keyboard(
            content.key,
            message_id,
            delay_after_sec=content.delay_after_sec,
            show_delay=show_delay,
        ),
    )
    await answer_stage(callback.message, content)


@router.callback_query(F.data.startswith("admin:delay:"))
async def admin_delay_start(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    message_id = int(callback.data.split(":")[-1])
    content = await store.get_stage_message(message_id)
    if content is None:
        await callback.answer("Сообщение не найдено", show_alert=True)
        return

    await state.set_state(AdminEdit.waiting_delay)
    await state.update_data(edit_message_id=message_id, edit_key=content.key)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "⏱ Сколько секунд ждать после этого сообщения "
            "перед следующим?\n"
            "Напиши число, например: 5\n"
            "0 — без паузы.",
            reply_markup=cancel_edit_keyboard(f"admin:edit:{content.key}"),
        )


@router.message(AdminEdit.waiting_delay, F.text)
async def admin_delay_save(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(message.from_user, settings):
        await message.answer("Недостаточно прав.")
        return

    plain = (message.text or "").strip()
    if plain in ADMIN_REPLY_BUTTONS:
        await state.clear()
        await _dispatch_admin_reply_button(message, store, plain)
        return

    if not plain.isdigit():
        await message.answer("Нужно целое число секунд, например 5.")
        return

    data = await state.get_data()
    message_id = data.get("edit_message_id")
    key = str(data.get("edit_key", ""))
    if message_id is None or key not in default_texts.TEXT_KEYS:
        await state.clear()
        await message.answer("Сессия сброшена.")
        return

    seconds = int(plain)
    saved = await store.set_delay_after(int(message_id), seconds)
    await state.clear()
    if saved is None:
        await message.answer("Сообщение не найдено.")
        return

    await message.answer(
        f"✅ Пауза после сообщения #{saved.position + 1}: {saved.delay_after_sec}с"
    )
    await _show_stage_editor(message, store, key)
    await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())


@router.message(AdminEdit.waiting_delay)
async def admin_delay_invalid(message: Message, settings: Settings) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await message.answer("Пришли число секунд, например 5.")


@router.callback_query(F.data.startswith("admin:replace:"))
async def admin_replace_message(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    message_id = int(callback.data.split(":")[-1])
    content = await store.get_stage_message(message_id)
    if content is None:
        await callback.answer("Сообщение не найдено", show_alert=True)
        return

    await state.set_state(AdminEdit.waiting_text)
    await state.update_data(
        edit_mode="replace",
        edit_key=content.key,
        edit_message_id=message_id,
    )
    await callback.answer()
    if callback.message:
        if is_button_key(content.key):
            hint = (
                "Текст кнопки — можно с премиум-эмодзи.\n"
                "Пример: 👤 Профиль\n"
                "(если у владельца бота Telegram Premium, "
                "премиум-эмодзи отобразятся на кнопке)"
            )
        else:
            hint = "текст / фото+текст / GIF+текст."
        await callback.message.answer(
            f"✏️ Пришлите замену для сообщения #{content.position + 1}:\n{hint}",
            reply_markup=cancel_edit_keyboard(f"admin:edit:{content.key}"),
        )


@router.callback_query(F.data.startswith("admin:delmsg:"))
async def admin_delete_message(
    callback: CallbackQuery,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    if not await _ensure_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    message_id = int(callback.data.split(":")[-1])
    content = await store.get_stage_message(message_id)
    if content is None:
        await callback.answer("Уже удалено", show_alert=True)
        return
    if is_button_key(content.key):
        await callback.answer("Кнопку нельзя удалить, только заменить", show_alert=True)
        return

    messages = await store.list_stage_messages(content.key)
    if len(messages) <= 1:
        await callback.answer("Нужно хотя бы одно сообщение в этапе", show_alert=True)
        return

    key = await store.delete_stage_message(message_id)
    await callback.answer("Удалено")
    if callback.message and key:
        await callback.message.answer("🗑 Сообщение удалено.")
        await _show_stage_editor(callback.message, store, key)


async def _save_from_message(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    *,
    with_media: bool,
) -> None:
    data = await state.get_data()
    mode = str(data.get("edit_mode", "replace"))
    key = str(data.get("edit_key", ""))
    message_id = data.get("edit_message_id")

    if key not in default_texts.TEXT_KEYS:
        await state.clear()
        await message.answer(
            "Сессия редактирования сброшена.",
            reply_markup=admin_reply_keyboard(),
        )
        return

    if is_button_key(key) and with_media:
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

    custom_emoji_note = ""
    if is_button_key(key):
        parsed = parse_button_label(html_value)
        if not parsed.text or parsed.text == "•" and not html_to_plain(html_value):
            await message.answer("Текст кнопки не может быть пустым.")
            return
        if "\n" in html_to_plain(html_value):
            await message.answer("Текст кнопки должен быть в одну строку.")
            return
        if len(parsed.text) > 64:
            await message.answer("Слишком длинно для кнопки (макс. 64 символа).")
            return
        if parsed.icon_custom_emoji_id:
            custom_emoji_note = (
                "\n✨ Премиум-эмодзи сохранён и будет на кнопке "
                "(нужен Premium у владельца бота)."
            )

    if mode == "add":
        if not html_value:
            html_value = ""
        saved = await store.add_stage_message(
            key,
            html_value,
            media_type=media_type,
            media_file_id=media_file_id,
        )
        await state.clear()
        title, _default = default_texts.TEXT_KEYS[key]
        await message.answer(f"✅ Добавлено в этап: {escape(title)}")
        await answer_stage(message, saved)
        await _show_stage_editor(message, store, key)
        await message.answer("👇 Панель:", reply_markup=admin_reply_keyboard())
        return

    # replace single message or whole button label
    if is_button_key(key):
        saved = await store.set_stage(key, html_value, clear_media=True)
    else:
        if message_id is None:
            await message.answer("Не выбрано сообщение для замены.")
            return
        if not html_value and media_file_id:
            previous = await store.get_stage_message(int(message_id))
            html_value = previous.text if previous else ""
        saved = await store.replace_stage_message(
            int(message_id),
            html_value,
            media_type=media_type,
            media_file_id=media_file_id,
            clear_media=not with_media,
        )
        if saved is None:
            await message.answer("Сообщение не найдено.")
            await state.clear()
            return

    await state.clear()
    title, _default = default_texts.TEXT_KEYS[key]
    note = custom_emoji_note
    if is_button_key(key) and key.startswith("btn_"):
        note += "\nНовые подписи кнопок появятся в следующем меню участника."
    await message.answer(f"✅ Сохранено: {escape(title)}{note}")
    if saved:
        await answer_stage(message, saved)
    await _show_stage_editor(message, store, key)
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

    plain = (message.text or "").strip()
    if plain in ADMIN_REPLY_BUTTONS:
        await state.clear()
        await _dispatch_admin_reply_button(message, store, plain)
        return

    await _save_from_message(message, state, store, with_media=False)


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
    await _save_from_message(message, state, store, with_media=True)


@router.message(AdminEdit.waiting_text)
async def admin_edit_invalid(message: Message, settings: Settings) -> None:
    if not await _ensure_admin(message.from_user, settings):
        return
    await message.answer("Пришлите текст, фото+текст или GIF+текст.")
