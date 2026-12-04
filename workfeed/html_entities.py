"""Convert workfeed HTML (incl. <tg-emoji>) to plain text + Telethon entities."""

from __future__ import annotations

import html as html_lib
import re
from typing import Any

# Telethon entity classes are imported lazily so bot-only installs still import.

_TAG_RE = re.compile(
    r"<tg-emoji emoji-id=\"(?P<eid>\d+)\">(?P<body>.*?)</tg-emoji>"
    r"|<b>(?P<bold>.*?)</b>"
    r"|<strong>(?P<strong>.*?)</strong>"
    r"|<i>(?P<italic>.*?)</i>"
    r"|<em>(?P<em>.*?)</em>"
    r"|<code>(?P<code>.*?)</code>"
    r"|<pre>(?P<pre>.*?)</pre>"
    r"|<(?P<strip>/?(?:u|s|strike|del|spoiler|tg-spoiler|a)(?:\s[^>]*)?)>",
    re.DOTALL | re.IGNORECASE,
)


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def html_to_telethon(html: str) -> tuple[str, list[Any]]:
    """Return (plain_text, list[MessageEntity…]) for Telethon send_message."""
    from telethon.tl.types import (
        MessageEntityBold,
        MessageEntityCode,
        MessageEntityCustomEmoji,
        MessageEntityItalic,
        MessageEntityPre,
    )

    text_parts: list[str] = []
    entities: list[Any] = []

    def _append(chunk: str) -> int:
        start = utf16_len("".join(text_parts))
        text_parts.append(chunk)
        return start

    pos = 0
    for match in _TAG_RE.finditer(html):
        if match.start() > pos:
            _append(html_lib.unescape(html[pos : match.start()]))
        if match.group("eid") is not None:
            body = html_lib.unescape(match.group("body") or "")
            start = _append(body)
            entities.append(
                MessageEntityCustomEmoji(
                    offset=start,
                    length=utf16_len(body),
                    document_id=int(match.group("eid")),
                )
            )
        elif match.group("bold") is not None or match.group("strong") is not None:
            body = html_lib.unescape(match.group("bold") or match.group("strong") or "")
            start = _append(body)
            entities.append(
                MessageEntityBold(offset=start, length=utf16_len(body))
            )
        elif match.group("italic") is not None or match.group("em") is not None:
            body = html_lib.unescape(match.group("italic") or match.group("em") or "")
            start = _append(body)
            entities.append(
                MessageEntityItalic(offset=start, length=utf16_len(body))
            )
        elif match.group("code") is not None:
            body = html_lib.unescape(match.group("code") or "")
            start = _append(body)
            entities.append(
                MessageEntityCode(offset=start, length=utf16_len(body))
            )
        elif match.group("pre") is not None:
            body = html_lib.unescape(match.group("pre") or "")
            start = _append(body)
            entities.append(
                MessageEntityPre(offset=start, length=utf16_len(body), language="")
            )
        # other tags stripped
        pos = match.end()
    if pos < len(html):
        _append(html_lib.unescape(html[pos:]))

    plain = "".join(text_parts)
    # Drop leftover crude tags if any.
    plain = re.sub(r"<[^>]+>", "", plain)
    return plain, entities
