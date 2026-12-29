"""Telegram giveaway bot.

Слушает сообщения в чате. С заданным маленьким шансом выбирает автора
сообщения и отправляет ему подарок (по умолчанию — мишку 🧸) со звёздного
баланса бота, затем пишет в чат поздравительное сообщение.
"""
from __future__ import annotations

import asyncio
import logging
import os
import random
from dataclasses import dataclass
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.methods import GetAvailableGifts, SendGift
from aiogram.types import Message
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()
WIN_CHANCE = float(os.getenv("WIN_CHANCE", "0.007"))
GIFT_EMOJI = os.getenv("GIFT_EMOJI", "🧸").strip()
GIFT_MAX_STARS = int(os.getenv("GIFT_MAX_STARS", "100"))
ALLOWED_CHATS = {
    int(x) for x in os.getenv("ALLOWED_CHATS", "").split(",") if x.strip()
}
COOLDOWN_SECONDS = int(os.getenv("COOLDOWN_SECONDS", "30"))

if not TOKEN:
    raise SystemExit("BOT_TOKEN is not set (edit .env)")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("workbot")

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


@dataclass
class GiftInfo:
    id: str
    emoji: str
    star_count: int


GIFT: Optional[GiftInfo] = None
LAST_WIN_AT: dict[int, float] = {}


async def refresh_gift() -> Optional[GiftInfo]:
    """Pick the cheapest available gift matching GIFT_EMOJI."""
    global GIFT
    gifts = await bot(GetAvailableGifts())
    candidates = [
        g for g in gifts.gifts
        if g.sticker and g.sticker.emoji == GIFT_EMOJI
        and g.star_count <= GIFT_MAX_STARS
        and (g.remaining_count is None or g.remaining_count > 0)
    ]
    if not candidates:
        candidates = [
            g for g in gifts.gifts
            if g.star_count <= GIFT_MAX_STARS
            and (g.remaining_count is None or g.remaining_count > 0)
        ]
    if not candidates:
        log.warning("no available gifts under %s stars", GIFT_MAX_STARS)
        GIFT = None
        return None
    candidates.sort(key=lambda g: g.star_count)
    chosen = candidates[0]
    GIFT = GiftInfo(
        id=chosen.id,
        emoji=chosen.sticker.emoji if chosen.sticker else GIFT_EMOJI,
        star_count=chosen.star_count,
    )
    log.info("gift: %s (id=%s, %s⭐)", GIFT.emoji, GIFT.id, GIFT.star_count)
    return GIFT


def mention(user) -> str:
    name = user.full_name or "друг"
    if user.username:
        return f"@{user.username}"
    return f"<a href='tg://user?id={user.id}'>{name}</a>"


@dp.message(Command("start", "help"))
async def cmd_help(m: Message) -> None:
    gift_line = (
        f"{GIFT.emoji} ({GIFT.star_count}⭐)" if GIFT else f"{GIFT_EMOJI}"
    )
    await m.answer(
        "<b>🎁 Бот раздач подарков</b>\n\n"
        f"Шанс на сообщение: <b>{WIN_CHANCE * 100:.3f}%</b>\n"
        f"Приз: <b>{gift_line}</b>\n\n"
        "Просто общайся в чате — подарки прилетают случайным участникам.\n\n"
        "Команды:\n"
        "/chance — показать текущий шанс\n"
        "/gift — показать текущий приз"
    )


@dp.message(Command("chance"))
async def cmd_chance(m: Message) -> None:
    await m.answer(f"🎲 Шанс: <b>{WIN_CHANCE * 100:.4f}%</b>")


@dp.message(Command("gift"))
async def cmd_gift(m: Message) -> None:
    await refresh_gift()
    if not GIFT:
        await m.answer("Подарки недоступны — проверь настройки.")
        return
    await m.answer(
        f"🎁 Текущий приз: <b>{GIFT.emoji}</b>\n"
        f"Стоимость: <b>{GIFT.star_count}⭐</b>"
    )


@dp.message(
    (F.text | F.sticker | F.photo | F.animation | F.voice | F.video | F.document)
    & ~F.from_user.is_bot
)
async def on_any_message(m: Message) -> None:
    if ALLOWED_CHATS and m.chat.id not in ALLOWED_CHATS:
        return
    if not m.from_user:
        return
    if random.random() >= WIN_CHANCE:
        return

    user_id = m.from_user.id
    now = asyncio.get_event_loop().time()
    if now - LAST_WIN_AT.get(user_id, 0.0) < COOLDOWN_SECONDS:
        return

    if GIFT is None:
        await refresh_gift()
    if GIFT is None:
        return

    try:
        await bot(SendGift(
            user_id=user_id,
            gift_id=GIFT.id,
            text=f"🎁 Подарок за активность в чате «{m.chat.title or ''}»",
        ))
    except TelegramBadRequest as e:
        msg = str(e).lower()
        if "balance" in msg or "stars" in msg:
            log.error("not enough stars on bot balance: %s", e)
            return
        if "gift" in msg and ("unavailable" in msg or "not" in msg):
            log.warning("gift unavailable, refreshing: %s", e)
            await refresh_gift()
            return
        if "user" in msg and "privacy" in msg:
            log.info("user %s blocks gifts via privacy settings", user_id)
            return
        log.exception("sendGift failed: %s", e)
        return
    except Exception as e:
        log.exception("sendGift failed: %s", e)
        return

    LAST_WIN_AT[user_id] = now

    await m.answer(
        f"🎉 <b>Раздачи подарков</b>\n\n"
        f"{mention(m.from_user)} получил <b>{GIFT.emoji}</b> "
        f"за активность в чате!\n\n"
        f"🎲 Шанс был: <b>{WIN_CHANCE * 100:.2f}%</b>\n"
        f"🧸 Общайся в чате и получай подарки"
    )


async def main() -> None:
    me = await bot.get_me()
    log.info("bot @%s started; chance=%.4f%%", me.username, WIN_CHANCE * 100)
    try:
        await refresh_gift()
    except Exception as e:
        log.warning("couldn't preload gifts (bot will retry on first win): %s", e)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
