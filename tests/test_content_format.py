from bot.content_format import button_label_from_html, has_custom_emoji_markup, html_to_plain


def test_html_to_plain_keeps_custom_emoji_fallback() -> None:
    raw = 'Привет <tg-emoji emoji-id="123">🔥</tg-emoji> мир'
    assert html_to_plain(raw) == "Привет 🔥 мир"


def test_html_to_plain_strips_other_tags() -> None:
    assert html_to_plain("<b>Жирный</b> текст") == "Жирный текст"


def test_button_label_detects_custom_emoji() -> None:
    raw = '<tg-emoji emoji-id="1">🔵</tg-emoji> <b>Профиль</b>'
    assert html_to_plain(raw) == "🔵 Профиль"
    assert has_custom_emoji_markup(raw)


def test_button_label_keeps_previous_emoji_for_custom_placeholder() -> None:
    raw = '<tg-emoji emoji-id="1">🔵</tg-emoji> <b>Профиль</b>'
    assert button_label_from_html(raw, previous="👤 Профиль") == "👤 Профиль"
    assert button_label_from_html("💚 Кабинет", previous="👤 Профиль") == "💚 Кабинет"
