from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_POST_NOW = "🎲 Пост сейчас"
BTN_PAUSE = "⏸ Пауза авто"
BTN_RESUME = "▶️ Авто снова"
BTN_STATUS = "ℹ️ Статус"
BTN_INTERVAL = "⏱ Интервал"
BTN_LIMITS = "📊 Лимиты"
BTN_USER_LIMITS = "👤 Лимит юзера"
BTN_TEMPLATE = "📝 Шаблон поста"


def admin_reply_keyboard(*, paused: bool) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_POST_NOW)],
            [
                KeyboardButton(text=BTN_RESUME if paused else BTN_PAUSE),
                KeyboardButton(text=BTN_STATUS),
            ],
            [
                KeyboardButton(text=BTN_INTERVAL),
                KeyboardButton(text=BTN_LIMITS),
            ],
            [KeyboardButton(text=BTN_USER_LIMITS)],
            [KeyboardButton(text=BTN_TEMPLATE)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Ворк-бот → другой канал",
    )
