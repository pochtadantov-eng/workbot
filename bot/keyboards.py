from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove

from bot import texts as default_texts
from bot.db import Application


def apply_keyboard(button_text: str | None = None) -> InlineKeyboardMarkup:
    label = button_text or default_texts.APPLY_BUTTON
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data="apply")]
        ]
    )


def remove_reply_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def admin_menu_keyboard(pending_count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"📥 Заявки ({pending_count})",
                    callback_data="admin:apps:pending",
                )
            ],
            [InlineKeyboardButton(text="📝 Тексты бота", callback_data="admin:texts")],
            [InlineKeyboardButton(text="📋 Все заявки", callback_data="admin:apps:all")],
        ]
    )


def texts_menu_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=title, callback_data=f"admin:edit:{key}")]
        for key, (title, _value) in default_texts.TEXT_KEYS.items()
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def application_action_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Принять",
                    callback_data=f"admin:accept:{user_id}",
                ),
                InlineKeyboardButton(
                    text="❌ Отклонить",
                    callback_data=f"admin:reject:{user_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Удалить",
                    callback_data=f"admin:delete:{user_id}",
                )
            ],
            [InlineKeyboardButton(text="⬅️ К списку", callback_data="admin:apps:pending")],
        ]
    )


def applications_list_keyboard(apps: list[Application]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for app in apps[:30]:
        mark = {"pending": "⏳", "accepted": "✅", "rejected": "❌"}.get(app.status, "•")
        label = f"{mark} {app.full_name}"
        if app.username:
            label += f" @{app.username}"
        rows.append(
            [InlineKeyboardButton(text=label[:64], callback_data=f"admin:app:{app.user_id}")]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Админка", callback_data="admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_edit_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="↩️ Отмена", callback_data="admin:texts")]
        ]
    )
