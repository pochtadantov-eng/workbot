from bot.content_format import (
    has_custom_emoji_markup,
    html_to_plain,
    parse_button_label,
)


def test_html_to_plain_keeps_custom_emoji_fallback() -> None:
    raw = 'Привет <tg-emoji emoji-id="123">🔥</tg-emoji> мир'
    assert html_to_plain(raw) == "Привет 🔥 мир"


def test_html_to_plain_strips_other_tags() -> None:
    assert html_to_plain("<b>Жирный</b> текст") == "Жирный текст"


def test_parse_button_label_extracts_premium_icon() -> None:
    raw = '<tg-emoji emoji-id="5010330434572125863">🔵</tg-emoji> <b>Профиль</b>'
    assert has_custom_emoji_markup(raw)
    label = parse_button_label(raw)
    assert label.text == "Профиль"
    assert label.icon_custom_emoji_id == "5010330434572125863"


def test_parse_button_label_plain_unicode() -> None:
    label = parse_button_label("👤 Профиль")
    assert label.text == "👤 Профиль"
    assert label.icon_custom_emoji_id is None
