from __future__ import annotations

from aiogram.types import InlineKeyboardButton, KeyboardButton

from bot.content_format import ButtonLabel, parse_button_label


def inline_button(
    label: ButtonLabel | str,
    *,
    callback_data: str | None = None,
    url: str | None = None,
) -> InlineKeyboardButton:
    parsed = label if isinstance(label, ButtonLabel) else parse_button_label(label)
    kwargs: dict = {"text": parsed.text}
    if parsed.icon_custom_emoji_id:
        kwargs["icon_custom_emoji_id"] = parsed.icon_custom_emoji_id
    if callback_data is not None:
        kwargs["callback_data"] = callback_data
    if url is not None:
        kwargs["url"] = url
    return InlineKeyboardButton(**kwargs)


def reply_button(label: ButtonLabel | str) -> KeyboardButton:
    parsed = label if isinstance(label, ButtonLabel) else parse_button_label(label)
    kwargs: dict = {"text": parsed.text}
    if parsed.icon_custom_emoji_id:
        kwargs["icon_custom_emoji_id"] = parsed.icon_custom_emoji_id
        # Reply keyboard text still needs a visible label; keep unicode if present.
        if parsed.text == "•":
            kwargs["text"] = "•"
    return KeyboardButton(**kwargs)
