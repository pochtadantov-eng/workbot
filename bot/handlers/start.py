from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import texts as default_texts
from bot.config import Settings
from bot.content_format import answer_stage_messages
from bot.db import ApplicationStore
from bot.form_message import build_application_form_messages
from bot.handlers.member import show_main_menu
from bot.keyboards import admin_reply_keyboard, apply_keyboard, remove_reply_keyboard
from bot.member_menu import nickname_from_application
from bot.states import ApplicationForm

router = Router(name="start")


async def _show_recruit_welcome(
    message: Message,
    store: ApplicationStore,
    *,
    clear_reply_keyboard: bool = False,
) -> None:
    welcome_messages = await store.list_stage_messages("welcome")
    button = await store.get_text("apply_button")
    # Attach apply button to the last welcome message.
    # If we also need to clear an old reply keyboard, send it on the first
    # text response via a real non-empty message (Telegram rejects " ").
    if clear_reply_keyboard:
        await message.answer(
            "♻️ Начинаем заново.",
            reply_markup=remove_reply_keyboard(),
        )
    await answer_stage_messages(
        message,
        welcome_messages,
        reply_markup=apply_keyboard(button),
    )


async def _open_member_work_menu(
    message: Message,
    store: ApplicationStore,
    user,
) -> None:
    app = await store.get_application(user.id)
    nickname = nickname_from_application(
        app.full_name if app else (user.first_name or "member"),
        app.username if app else user.username,
    )
    await store.ensure_member(user_id=user.id, nickname=nickname)
    await show_main_menu(message, store)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    await state.clear()
    user = message.from_user

    # Accepted members ALWAYS get work menu only — never «подать заявку».
    # (Also covers admins who were accepted as members; use /admin for panel.)
    if user and await store.is_accepted_member(user.id):
        await _open_member_work_menu(message, store, user)
        if settings.is_admin(user.id, user.username):
            await message.answer(
                "🛠 Админ-панель: /admin",
            )
        return

    if user and settings.is_admin(user.id, user.username):
        await _show_recruit_welcome(message, store)
        pending = await store.list_applications(status="pending")
        await message.answer(
            "🛠 Ты в режиме админа.\n"
            f"Заявок в ожидании: {len(pending)}\n"
            "\n"
            "Кнопки панели внизу. Можно свернуть иконкой клавиатуры "
            "или кнопкой «🙈 Скрыть панель».\n"
            "Вернуть панель: /admin",
            reply_markup=admin_reply_keyboard(),
        )
        return

    # Rejected users can start over from the beginning.
    was_rejected = False
    if user:
        was_rejected = await store.clear_rejected_application(user.id)

    if user and await store.has_pending_application(user.id):
        await answer_stage_messages(
            message, await store.list_stage_messages("already_submitted")
        )
        return

    await _show_recruit_welcome(
        message,
        store,
        clear_reply_keyboard=was_rejected,
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, store: ApplicationStore) -> None:
    await state.clear()
    await message.answer(default_texts.CANCELLED)


@router.callback_query(F.data == "apply")
async def on_apply(
    callback: CallbackQuery,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    user = callback.from_user
    # Accepted members must never start the application form again.
    if user and await store.is_accepted_member(user.id):
        await callback.answer()
        if callback.message:
            await show_main_menu(callback.message, store)
        return

    if user:
        await store.clear_rejected_application(user.id)

    if (
        user
        and not settings.is_admin(user.id, user.username)
        and await store.has_pending_application(user.id)
    ):
        await callback.answer()
        if callback.message:
            await answer_stage_messages(
                callback.message, await store.list_stage_messages("already_submitted")
            )
        return

    await state.set_state(ApplicationForm.waiting_answers)
    await callback.answer()
    if callback.message:
        form_messages = await build_application_form_messages(store)
        await answer_stage_messages(callback.message, form_messages)
