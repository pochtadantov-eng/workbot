from __future__ import annotations

import re
from html import escape, unescape

from aiogram.enums import ParseMode
from aiogram.types import Message

TG_EMOJI_RE = re.compile(
    r'<tg-emoji\s+emoji-id="(\d+)">(.*?)</tg-emoji>',
    flags=re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")


def message_to_html(message: Message) -> str:
    """Keep custom Telegram emoji ids via HTML (<tg-emoji ...>)."""
    html = getattr(message, "html_text", None)
    if html:
        return html.strip()
    return escape((message.text or "").strip())


def html_to_plain(value: str) -> str:
    """Button labels cannot use custom emoji markup — keep unicode fallbacks."""
    plain = TG_EMOJI_RE.sub(r"\2", value)
    plain = TAG_RE.sub("", plain)
    return unescape(plain).strip()


async def answer_html(target: Message, text: str, **kwargs):
    return await target.answer(text, parse_mode=ParseMode.HTML, **kwargs)


async def edit_html(target: Message, text: str, **kwargs):
    return await target.edit_text(text, parse_mode=ParseMode.HTML, **kwargs)


async def send_html(bot, chat_id: int, text: str, **kwargs):
    return await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, **kwargs)
