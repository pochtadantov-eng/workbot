from workfeed.html_entities import html_to_telethon, utf16_len


def test_tg_emoji_parsed() -> None:
    html = (
        '<tg-emoji emoji-id="5787632176988165361">💰</tg-emoji> ВОРК\n'
        "Сумма: 90"
        '<tg-emoji emoji-id="5409048419211682843">💵</tg-emoji>'
    )
    text, entities = html_to_telethon(html)
    assert text.startswith("💰")
    assert "90" in text
    assert any(
        getattr(e, "document_id", None) == 5787632176988165361 for e in entities
    )
    assert any(
        getattr(e, "document_id", None) == 5409048419211682843 for e in entities
    )
    # offsets are UTF-16
    assert entities[0].offset == 0
    assert entities[0].length == utf16_len("💰")
