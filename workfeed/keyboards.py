from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_RANDOM_POST = "🎲 Рандом пост"
BTN_NEW_POST = "✍️ Свой пост"
BTN_CANCEL = "❌ Отмена"
BTN_PUBLISH = "✅ В канал"
BTN_REROLL = "🎲 Ещё раз"
BTN_EDIT = "✏️ Переделать"


def admin_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_RANDOM_POST)],
            [KeyboardButton(text=BTN_NEW_POST)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Ворк-пост в канал",
    )


def preview_keyboard(*, allow_reroll: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text=BTN_PUBLISH, callback_data="wf:publish"),
        ]
    ]
    if allow_reroll:
        rows.append(
            [InlineKeyboardButton(text=BTN_REROLL, callback_data="wf:reroll")]
        )
    else:
        rows.append(
            [InlineKeyboardButton(text=BTN_EDIT, callback_data="wf:redo")]
        )
    rows.append(
        [InlineKeyboardButton(text=BTN_CANCEL, callback_data="wf:cancel")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
