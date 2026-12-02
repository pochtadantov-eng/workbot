from __future__ import annotations

from aiogram.filters import Filter
from aiogram.types import Message

from bot.content_format import html_to_plain
from bot.db import ApplicationStore


class ButtonText(Filter):
    """Match a reply-keyboard press against an editable button label in the DB."""

    def __init__(self, key: str) -> None:
        self.key = key

    async def __call__(self, message: Message, store: ApplicationStore) -> bool:
        expected = html_to_plain(await store.get_text(self.key)).strip()
        if not expected or not message.text:
            return False
        return message.text.strip() == expected
