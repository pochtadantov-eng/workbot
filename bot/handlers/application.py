from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import Settings
from bot.db import ApplicationStore
from bot.states import ApplicationForm
from bot import texts

router = Router(name="application")


def _full_name(message: Message) -> str:
    user = message.from_user
    if user is None:
        return "unknown"
    parts = [user.first_name or "", user.last_name or ""]
    name = " ".join(part for part in parts if part).strip()
    return name or (user.username or str(user.id))


@router.message(ApplicationForm.waiting_source, F.text)
async def on_source(message: Message, state: FSMContext) -> None:
    source = (message.text or "").strip()
    if not source:
        await message.answer(texts.NEED_TEXT)
        return

    await state.update_data(source=source)
    await state.set_state(ApplicationForm.waiting_answers)
    await message.answer(texts.APPLICATION_FORM)


@router.message(ApplicationForm.waiting_source)
async def on_source_invalid(message: Message) -> None:
    await message.answer(texts.NEED_TEXT)


@router.message(ApplicationForm.waiting_answers, F.text)
async def on_answers(
    message: Message,
    state: FSMContext,
    store: ApplicationStore,
    settings: Settings,
) -> None:
    answers = (message.text or "").strip()
    if not answers:
        await message.answer(texts.NEED_TEXT)
        return

    user = message.from_user
    if user is None:
        await message.answer(texts.NEED_TEXT)
        return

    if await store.has_application(user.id):
        await state.clear()
        await message.answer(texts.ALREADY_SUBMITTED)
        return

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
    await message.answer(texts.APPLICATION_SUCCESS)

    if settings.admin_chat_id and message.bot:
        username = f"@{application.username}" if application.username else "—"
        admin_text = (
            "🆕 Новая заявка GREEN PROJECT\n"
            f"ID: {application.user_id}\n"
            f"Имя: {application.full_name}\n"
            f"Username: {username}\n"
            f"Откуда узнали: {application.source}\n"
            f"Ответы:\n{application.answers}"
        )
        await message.bot.send_message(settings.admin_chat_id, admin_text)


@router.message(ApplicationForm.waiting_answers)
async def on_answers_invalid(message: Message) -> None:
    await message.answer(texts.NEED_TEXT)
