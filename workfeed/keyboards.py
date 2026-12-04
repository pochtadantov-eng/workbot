from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_POST_NOW = "🎲 Пост сейчас"
BTN_PAUSE = "⏸ Пауза авто"
BTN_RESUME = "▶️ Авто снова"
BTN_STATUS = "ℹ️ Статус"
BTN_INTERVAL = "⏱ Интервал"
BTN_LIMITS = "📊 День воркеров"
BTN_VIP_DAILY = "💎 День VIP"
BTN_USER_LIMITS = "👤 Лимит юзера"
BTN_VIP_AMOUNTS = "💎 Суммы VIP"
BTN_WORKER_AMOUNTS = "👥 Суммы воркеров"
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
                KeyboardButton(text=BTN_TEMPLATE),
            ],
            [
                KeyboardButton(text=BTN_VIP_AMOUNTS),
                KeyboardButton(text=BTN_WORKER_AMOUNTS),
            ],
            [
                KeyboardButton(text=BTN_VIP_DAILY),
                KeyboardButton(text=BTN_LIMITS),
            ],
            [KeyboardButton(text=BTN_USER_LIMITS)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Ворк-бот → другой канал",
    )
