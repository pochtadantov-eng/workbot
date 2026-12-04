from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from workfeed.config import Settings
from workfeed.keyboards import (
    BTN_CANCEL,
    BTN_NEW_POST,
    BTN_RANDOM_POST,
    admin_reply_keyboard,
    preview_keyboard,
)
from workfeed.states import WorkPost
from workfeed.templates import (
    POST_HINT,
    PREVIEW_PREFIX,
    WELCOME,
    format_work_post,
    render_random_post,
)

router = Router(name="workfeed")


def _is_admin(message_user, settings: Settings) -> bool:
    if message_user is None:
        return False
    return settings.is_admin(message_user.id, message_user.username)


async def _require_admin(message: Message, settings: Settings) -> bool:
    if _is_admin(message.from_user, settings):
        return True
    await message.answer("Нет доступа. Этот бот только для админов GREEN PROJECT.")
    return False


async def _store_text_draft(state: FSMContext, text: str, *, random_mode: bool) -> None:
    await state.update_data(
        kind="text",
        file_id=None,
        text=text,
        random_mode=random_mode,
    )
    await state.set_state(WorkPost.confirming)


async def _send_text_preview(message: Message, text: str, *, random_mode: bool) -> None:
    await message.answer(
        PREVIEW_PREFIX + text,
        parse_mode="HTML",
        reply_markup=preview_keyboard(allow_reroll=random_mode),
    )


@router.message(CommandStart())
async def cmd_start(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    await state.clear()
    if not await _require_admin(message, settings):
        return
    await message.answer(
        WELCOME,
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(),
    )


@router.message(Command("cancel"))
@router.message(F.text == BTN_CANCEL)
async def cmd_cancel(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.clear()
    await message.answer(
        "Отменено. Жми «🎲 Рандом пост», когда нужно в канал.",
        reply_markup=admin_reply_keyboard(),
    )


@router.message(Command("random"))
@router.message(F.text == BTN_RANDOM_POST)
async def random_post(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    text = render_random_post()
    await _store_text_draft(state, text, random_mode=True)
    await _send_text_preview(message, text, random_mode=True)


@router.message(Command("post"))
@router.message(F.text == BTN_NEW_POST)
async def start_post(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkPost.waiting_content)
    await message.answer(POST_HINT, parse_mode="HTML")


@router.message(WorkPost.waiting_content, F.photo)
async def draft_photo(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    photo = message.photo[-1]
    caption = format_work_post(message.caption or "")
    await state.update_data(
        kind="photo",
        file_id=photo.file_id,
        text=caption,
        random_mode=False,
    )
    await state.set_state(WorkPost.confirming)
    await message.answer_photo(
        photo.file_id,
        caption=PREVIEW_PREFIX + caption,
        parse_mode="HTML",
        reply_markup=preview_keyboard(allow_reroll=False),
    )


@router.message(WorkPost.waiting_content, F.video)
async def draft_video(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    assert message.video is not None
    caption = format_work_post(message.caption or "")
    await state.update_data(
        kind="video",
        file_id=message.video.file_id,
        text=caption,
        random_mode=False,
    )
    await state.set_state(WorkPost.confirming)
    await message.answer_video(
        message.video.file_id,
        caption=PREVIEW_PREFIX + caption,
        parse_mode="HTML",
        reply_markup=preview_keyboard(allow_reroll=False),
    )


@router.message(WorkPost.waiting_content, F.text)
async def draft_text(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    text = format_work_post(message.text or "")
    await _store_text_draft(state, text, random_mode=False)
    await _send_text_preview(message, text, random_mode=False)


@router.callback_query(F.data == "wf:reroll")
async def reroll_post(
    callback: CallbackQuery, state: FSMContext, settings: Settings
) -> None:
    if not _is_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    text = render_random_post()
    await _store_text_draft(state, text, random_mode=True)
    await callback.answer("Новый рандом")
    if callback.message:
        await callback.message.answer(
            PREVIEW_PREFIX + text,
            parse_mode="HTML",
            reply_markup=preview_keyboard(allow_reroll=True),
        )


@router.callback_query(F.data == "wf:redo")
async def redo_post(
    callback: CallbackQuery, state: FSMContext, settings: Settings
) -> None:
    if not _is_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(WorkPost.waiting_content)
    await callback.answer()
    if callback.message:
        await callback.message.answer(POST_HINT, parse_mode="HTML")


@router.callback_query(F.data == "wf:cancel")
async def cancel_post(
    callback: CallbackQuery, state: FSMContext, settings: Settings
) -> None:
    if not _is_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await callback.answer("Отменено")
    if callback.message:
        await callback.message.answer(
            "Ок. Жми «🎲 Рандом пост», когда нужно.",
            reply_markup=admin_reply_keyboard(),
        )


@router.callback_query(F.data == "wf:publish")
async def publish_post(
    callback: CallbackQuery, state: FSMContext, settings: Settings
) -> None:
    if not _is_admin(callback.from_user, settings):
        await callback.answer("Нет доступа", show_alert=True)
        return
    data = await state.get_data()
    kind = data.get("kind")
    text = data.get("text") or "💰 <b>ВОРК</b>"
    file_id = data.get("file_id")
    if not kind:
        await callback.answer("Черновик пуст — сделай пост заново", show_alert=True)
        return

    bot = callback.bot
    if bot is None:
        await callback.answer("Бот недоступен", show_alert=True)
        return

    channel = settings.channel_id
    try:
        if kind == "photo" and file_id:
            await bot.send_photo(
                channel, photo=file_id, caption=text, parse_mode="HTML"
            )
        elif kind == "video" and file_id:
            await bot.send_video(
                channel, video=file_id, caption=text, parse_mode="HTML"
            )
        else:
            await bot.send_message(channel, text, parse_mode="HTML")
    except Exception as exc:  # noqa: BLE001 — show Telegram error to admin
        await callback.answer()
        if callback.message:
            await callback.message.answer(
                "❌ Не удалось отправить в канал.\n"
                f"<code>{type(exc).__name__}: {exc}</code>\n"
                "\n"
                "Проверь: бот — админ канала, право «Публикация сообщений», "
                "в .env верный WORKFEED_CHANNEL_ID.",
                parse_mode="HTML",
            )
        return

    await state.clear()
    await callback.answer("Опубликовано")
    if callback.message:
        await callback.message.answer(
            "✅ Пост ушёл в канал.",
            reply_markup=admin_reply_keyboard(),
        )
