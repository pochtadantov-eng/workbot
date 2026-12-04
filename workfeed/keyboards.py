from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_NEW_POST = "✍️ Сделать пост"
BTN_CANCEL = "❌ Отмена"
BTN_PUBLISH = "✅ В канал"
BTN_EDIT = "✏️ Переделать"


def admin_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_NEW_POST)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Ворк-пост в канал",
    )


def preview_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=BTN_PUBLISH, callback_data="wf:publish"),
                InlineKeyboardButton(text=BTN_EDIT, callback_data="wf:redo"),
            ],
            [InlineKeyboardButton(text=BTN_CANCEL, callback_data="wf:cancel")],
        ]
    )
