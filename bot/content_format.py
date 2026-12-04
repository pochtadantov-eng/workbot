from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from html import escape, unescape

from aiogram.enums import ParseMode
from aiogram.types import Message

TG_EMOJI_RE = re.compile(
    r'<tg-emoji\s+emoji-id="(\d+)">(.*?)</tg-emoji>',
    flags=re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")

MEDIA_CAPTION_LIMIT = 1024


@dataclass(frozen=True, slots=True)
class StageContent:
    key: str
    text: str
    media_type: str | None = None
    media_file_id: str | None = None
    message_id: int | None = None
    position: int = 0
    delay_after_sec: int = 0

    @property
    def has_media(self) -> bool:
        return bool(self.media_type and self.media_file_id)


def message_to_html(message: Message) -> str:
    """Keep custom Telegram emoji ids via HTML (<tg-emoji ...>)."""
    html = getattr(message, "html_text", None)
    if html:
        return html.strip()
    caption_html = getattr(message, "html_caption", None)
    if caption_html:
        return caption_html.strip()
    if message.caption:
        return escape(message.caption.strip())
    return escape((message.text or "").strip())


def html_to_plain(value: str) -> str:
    """Button labels cannot use custom emoji markup — keep unicode fallbacks."""
    plain = TG_EMOJI_RE.sub(r"\2", value)
    plain = TAG_RE.sub("", plain)
    return unescape(plain).strip()


def has_custom_emoji_markup(value: str) -> bool:
    return bool(TG_EMOJI_RE.search(value or ""))


@dataclass(frozen=True, slots=True)
class ButtonLabel:
    """Inline/reply button text + optional premium icon (Bot API icon_custom_emoji_id)."""

    text: str
    icon_custom_emoji_id: str | None = None


def first_custom_emoji_id(value: str) -> str | None:
    match = TG_EMOJI_RE.search(value or "")
    return match.group(1) if match else None


def parse_button_label(value: str) -> ButtonLabel:
    """
    Build a keyboard button label from stored HTML.
    Premium <tg-emoji> becomes icon_custom_emoji_id; button text stays plain.
    """
    raw = value or ""
    match = TG_EMOJI_RE.search(raw)
    icon_id = match.group(1) if match else None
    plain = html_to_plain(raw)
    if icon_id and match is not None:
        # Drop the custom-emoji fallback glyph from the visible text
        # (Telegram draws the premium icon separately before the label).
        fallback = html_to_plain(match.group(2) or "")
        if fallback and plain.startswith(fallback):
            plain = plain[len(fallback) :].lstrip()
        else:
            for placeholder in ("🔵", "⚪️", "⚫", "⬤"):
                if plain.startswith(placeholder):
                    plain = plain[len(placeholder) :].lstrip()
                    break
    text = plain.strip() or "•"
    return ButtonLabel(text=text[:64], icon_custom_emoji_id=icon_id)


def button_label_from_html(value: str, *, previous: str | None = None) -> str:
    """Compatibility helper: plain button text only."""
    del previous  # kept for older call sites
    return parse_button_label(value).text


def extract_media(message: Message) -> tuple[str | None, str | None]:
    """Return (media_type, file_id) for photo / GIF / animation."""
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.animation:
        return "animation", message.animation.file_id
    document = message.document
    if document:
        mime = (document.mime_type or "").lower()
        name = (document.file_name or "").lower()
        if mime in {"image/gif", "video/mp4"} or name.endswith((".gif", ".mp4")):
            return "animation", document.file_id
        if mime.startswith("image/"):
            return "photo", document.file_id
    return None, None


async def answer_html(target: Message, text: str, **kwargs):
    return await target.answer(text, parse_mode=ParseMode.HTML, **kwargs)


async def send_html(bot, chat_id: int, text: str, **kwargs):
    return await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, **kwargs)


async def answer_stage(target: Message, content: StageContent, **kwargs):
    """Send one stage message as text, or photo/GIF + caption."""
    text = content.text or ""
    reply_markup = kwargs.pop("reply_markup", None)

    if not content.has_media:
        if not text:
            return await target.answer(" ", reply_markup=reply_markup)
        return await answer_html(target, text, reply_markup=reply_markup, **kwargs)

    file_id = content.media_file_id
    assert file_id is not None
    media_type = content.media_type

    use_caption = bool(text) and len(text) <= MEDIA_CAPTION_LIMIT
    caption = text if use_caption else None
    common = {
        "caption": caption,
        "parse_mode": ParseMode.HTML if caption else None,
        "reply_markup": reply_markup if use_caption or not text else None,
        **kwargs,
    }

    if media_type == "photo":
        sent = await target.answer_photo(file_id, **common)
    elif media_type == "animation":
        sent = await target.answer_animation(file_id, **common)
    else:
        sent = await target.answer_document(file_id, **common)

    if text and not use_caption:
        await answer_html(target, text, reply_markup=reply_markup)
    return sent


async def answer_stage_messages(
    target: Message,
    messages: list[StageContent],
    *,
    reply_markup=None,
) -> None:
    """Send all messages of a stage in order. Keyboard attaches to the last one."""
    if not messages:
        if reply_markup is not None:
            await target.answer(" ", reply_markup=reply_markup)
        return

    for index, content in enumerate(messages):
        markup = reply_markup if index == len(messages) - 1 else None
        await answer_stage(target, content, reply_markup=markup)
        if index < len(messages) - 1 and content.delay_after_sec > 0:
            await asyncio.sleep(content.delay_after_sec)


async def send_stage(bot, chat_id: int, content: StageContent, **kwargs):
    text = content.text or ""
    reply_markup = kwargs.pop("reply_markup", None)

    if not content.has_media:
        return await send_html(bot, chat_id, text, reply_markup=reply_markup, **kwargs)

    file_id = content.media_file_id
    assert file_id is not None
    use_caption = bool(text) and len(text) <= MEDIA_CAPTION_LIMIT
    caption = text if use_caption else None
    common = {
        "caption": caption,
        "parse_mode": ParseMode.HTML if caption else None,
        "reply_markup": reply_markup if use_caption or not text else None,
        **kwargs,
    }

    if content.media_type == "photo":
        sent = await bot.send_photo(chat_id, file_id, **common)
    elif content.media_type == "animation":
        sent = await bot.send_animation(chat_id, file_id, **common)
    else:
        sent = await bot.send_document(chat_id, file_id, **common)

    if text and not use_caption:
        await send_html(bot, chat_id, text, reply_markup=reply_markup)
    return sent


async def send_stage_messages(bot, chat_id: int, messages: list[StageContent], **kwargs) -> None:
    reply_markup = kwargs.pop("reply_markup", None)
    if not messages:
        return
    for index, content in enumerate(messages):
        markup = reply_markup if index == len(messages) - 1 else None
        await send_stage(bot, chat_id, content, reply_markup=markup, **kwargs)
        if index < len(messages) - 1 and content.delay_after_sec > 0:
            await asyncio.sleep(content.delay_after_sec)
