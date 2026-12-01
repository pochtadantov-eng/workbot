from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot import texts as default_texts
from bot.config import Settings
from bot.content_format import answer_stage
from bot.db import ApplicationStore
from bot.keyboards import application_action_keyboard
from bot.states import ApplicationForm

router = Router(name="application")


def _full_name(message: Message) -> str:
    user = message.from_user
    if user is None:
        return "unknown"
    parts = [user.first_name or "", user.last_name or ""]
    name = " ".join(part for part in parts if part).strip()
    return name or (user.username or str(user.id))


@router.message(ApplicationForm.waiting_source, F.text)
async def on_source(message: Message, state: FSMContext, store: ApplicationStore) -> None:
    source = (message.text or "").strip()
    if not source:
        await message.answer(default_texts.NEED_TEXT)
        return

    await state.update_data(source=source)
    await state.set_state(ApplicationForm.waiting_answers)
    # First intro ("заполните анкету ниже"), then the form itself.
    await answer_stage(message, await store.get_stage("application_form_intro"))
    await answer_stage(message, await store.get_stage("application_form"))


@router.message(ApplicationForm.waiting_source)
async def on_source_invalid(message: Message) -> None:
    await message.answer(default_texts.NEED_TEXT)


@router.message(ApplicationForm.waiting_answers, F.text)
async def on_answers(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    answers = (message.text or "").strip()
    if not answers:
        await message.answer(default_texts.NEED_TEXT)
        return

    user = message.from_user
    if user is None:
        await message.answer(default_texts.NEED_TEXT)
        return

    if await store.has_application(user.id) and not settings.is_admin(
        user.id, user.username
    ):
        await state.clear()
        await answer_stage(message, await store.get_stage("already_submitted"))
        return

    # Allow admin re-submit for testing: replace old row.
    if await store.has_application(user.id):
        await store.delete_application(user.id)

    data = await state.get_data()
    source = str(data.get("source", "")).strip() or "не указано"

    application = await store.save_application(
        user_id=user.id,
        username=user.username,
        full_name=_full_name(message),
        source=source,
        answers=answers,
    )
    await state.clear()
    await answer_stage(message, await store.get_stage("application_success"))

    if message.bot:
        username = f"@{application.username}" if application.username else "—"
        admin_text = (
            "🆕 Новая заявка GREEN PROJECT\n"
            f"ID: {application.user_id}\n"
            f"Имя: {application.full_name}\n"
            f"Username: {username}\n"
            f"Откуда узнали: {application.source}\n"
            f"Ответы:\n{application.answers}"
        )
        for admin_id in settings.admin_ids:
            try:
                await message.bot.send_message(
                    admin_id,
                    admin_text,
                    reply_markup=application_action_keyboard(application.user_id),
                )
            except Exception:
                continue


@router.message(ApplicationForm.waiting_answers)
async def on_answers_invalid(message: Message) -> None:
    await message.answer(default_texts.NEED_TEXT)
