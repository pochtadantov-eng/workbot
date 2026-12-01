from bot.content_format import html_to_plain


def test_html_to_plain_keeps_custom_emoji_fallback() -> None:
    raw = 'Привет <tg-emoji emoji-id="123">🔥</tg-emoji> мир'
    assert html_to_plain(raw) == "Привет 🔥 мир"


def test_html_to_plain_strips_other_tags() -> None:
    assert html_to_plain("<b>Жирный</b> текст") == "Жирный текст"
