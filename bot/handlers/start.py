from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.db import ApplicationStore
from bot.keyboards import apply_keyboard
from bot.states import ApplicationForm
from bot import texts

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, store: ApplicationStore) -> None:
    await state.clear()

    if message.from_user and await store.has_application(message.from_user.id):
        await message.answer(texts.ALREADY_SUBMITTED)
        return

    await message.answer(texts.WELCOME, reply_markup=apply_keyboard())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.CANCELLED)


@router.callback_query(F.data == "apply")
async def on_apply(callback: CallbackQuery, state: FSMContext, store: ApplicationStore) -> None:
    user = callback.from_user
    if user and await store.has_application(user.id):
        await callback.answer()
        if callback.message:
            await callback.message.answer(texts.ALREADY_SUBMITTED)
        return

    await state.set_state(ApplicationForm.waiting_source)
    await callback.answer()
    if callback.message:
        await callback.message.answer(texts.SOURCE_QUESTION)
