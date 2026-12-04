from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from workfeed.config import Settings
from workfeed.keyboards import (
    BTN_PAUSE,
    BTN_POST_NOW,
    BTN_RESUME,
    BTN_STATUS,
    admin_reply_keyboard,
)
from workfeed.scheduler import AutoPoster
from workfeed.templates import WELCOME

router = Router(name="workfeed")


def _is_admin(message_user, settings: Settings) -> bool:
    if message_user is None:
        return False
    return settings.is_admin(message_user.id, message_user.username)


async def _require_admin(message: Message, settings: Settings) -> bool:
    if _is_admin(message.from_user, settings):
        return True
    await message.answer(
        "Это отдельный бот ворк-ленты. Доступ только у админов GREEN PROJECT."
    )
    return False


@router.message(CommandStart())
async def cmd_start(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    await message.answer(
        WELCOME.format(
            channel=settings.channel_id,
            auto="включён" if settings.auto_post and not poster.paused else "на паузе",
            min_m=settings.interval_min_sec // 60,
            max_m=settings.interval_max_sec // 60,
        ),
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("post"))
@router.message(F.text == BTN_POST_NOW)
async def post_now(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    if message.bot is None:
        return
    try:
        text = await poster.publish_once(message.bot)
    except Exception as exc:  # noqa: BLE001
        await message.answer(
            "❌ Не удалось отправить в канал.\n"
            f"<code>{type(exc).__name__}: {exc}</code>\n"
            "Бот должен быть админом канала с правом постить.",
            parse_mode="HTML",
            reply_markup=admin_reply_keyboard(paused=poster.paused),
        )
        return
    await message.answer(
        "✅ Ушло в канал:\n\n" + text,
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("pause"))
@router.message(F.text == BTN_PAUSE)
async def pause_auto(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    poster.paused = True
    await message.answer(
        "⏸ Авто-постинг на паузе. Канал больше не получает рандом-посты, "
        "пока не нажмёшь «Авто снова».",
        reply_markup=admin_reply_keyboard(paused=True),
    )


@router.message(Command("resume"))
@router.message(F.text == BTN_RESUME)
async def resume_auto(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    poster.paused = False
    if message.bot is not None:
        poster.start(message.bot)
    await message.answer(
        "▶️ Авто-постинг снова работает.",
        reply_markup=admin_reply_keyboard(paused=False),
    )


@router.message(Command("status"))
@router.message(F.text == BTN_STATUS)
async def status(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    state = "⏸ пауза" if poster.paused else "▶️ активен"
    await message.answer(
        "ℹ️ <b>Отдельный ворк-бот</b>\n"
        f"Канал: <code>{settings.channel_id}</code>\n"
        f"Авто: {state}\n"
        f"Интервал: {settings.interval_min_sec // 60}–"
        f"{settings.interval_max_sec // 60} мин\n"
        "\n"
        "В посте меняются только: юзернейм, направление, сумма, время.",
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )
