from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from bot import texts as default_texts
from bot.button_utils import inline_button
from bot.content_format import parse_button_label
from bot.db import Application
from bot.member_texts import BTN_MENU

# Reply-keyboard labels for admins (shown under the chat input; can be hidden).
BTN_ADMIN_PANEL = "🛠 Админ панель"
BTN_PENDING = "📥 Заявки"
BTN_ALL = "📋 Все заявки"
BTN_TEXTS = "📝 Тексты"
BTN_MEMBERS = "👥 Участники"
BTN_PREVIEW = "👁 Превью /start"
BTN_HIDE_ADMIN = "🙈 Скрыть панель"

# Persistent bottom button for accepted members — always reopens work menu.
BTN_MEMBER_MENU = BTN_MENU


def apply_keyboard(button_text: str | None = None) -> InlineKeyboardMarkup:
    label = parse_button_label(button_text or default_texts.APPLY_BUTTON)
    return InlineKeyboardMarkup(
        inline_keyboard=[[inline_button(label, callback_data="apply")]]
    )


def admin_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ADMIN_PANEL)],
            [KeyboardButton(text=BTN_PENDING), KeyboardButton(text=BTN_ALL)],
            [KeyboardButton(text=BTN_TEXTS), KeyboardButton(text=BTN_MEMBERS)],
            [KeyboardButton(text=BTN_PREVIEW), KeyboardButton(text=BTN_HIDE_ADMIN)],
        ],
        resize_keyboard=True,
        # Not persistent: Telegram lets you swipe/collapse the keyboard.
        is_persistent=False,
        one_time_keyboard=False,
        input_field_placeholder="Админ-панель GREEN PROJECT",
    )


def remove_reply_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def member_bottom_keyboard(
    menu_label: str | None = None,
    *,
    include_admin: bool = False,
) -> ReplyKeyboardMarkup:
    """Bottom reply keys for members. Admins also get «Админ панель»."""
    label = (menu_label or BTN_MEMBER_MENU).strip() or BTN_MEMBER_MENU
    rows: list[list[KeyboardButton]] = [[KeyboardButton(text=label[:64])]]
    if include_admin:
        rows.append([KeyboardButton(text=BTN_ADMIN_PANEL)])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        is_persistent=True,
        one_time_keyboard=False,
        input_field_placeholder="Меню GREEN PROJECT",
    )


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
            [
                InlineKeyboardButton(
                    text="🏆 Топ-воркеры (неделя)",
                    callback_data="admin:edit:top_workers",
                )
            ],
            [InlineKeyboardButton(text="👥 Участники / баланс", callback_data="admin:members")],
            [InlineKeyboardButton(text="📋 Все заявки", callback_data="admin:apps:all")],
        ]
    )


def members_list_keyboard(members: list) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for member in members[:30]:
        label = f"{member.nickname} · {member.earned:.1f}$ · {member.user_id}"
        rows.append(
            [
                InlineKeyboardButton(
                    text=label[:64],
                    callback_data=f"admin:member:{member.user_id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="🔎 Найти по ID/@username",
                callback_data="admin:member:find",
            )
        ]
    )
    rows.append([InlineKeyboardButton(text="⬅️ Админка", callback_data="admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def member_manage_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💵 Заработано $",
                    callback_data=f"admin:memearn:{user_id}",
                ),
                InlineKeyboardButton(
                    text="📈 Процент",
                    callback_data=f"admin:mempct:{user_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="➕ Пополнение ворка",
                    callback_data=f"admin:memtopup:{user_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="💳 Список пополнений",
                    callback_data=f"admin:memtops:{user_id}",
                )
            ],
            [InlineKeyboardButton(text="⬅️ К участникам", callback_data="admin:members")],
        ]
    )


def topups_manage_keyboard(user_id: int, topups: list) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in topups[:20]:
        label = f"🗑 {item.title} {item.amount:.1f}$"
        rows.append(
            [
                InlineKeyboardButton(
                    text=label[:64],
                    callback_data=f"admin:deltop:{item.id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="➕ Добавить",
                callback_data=f"admin:memtopup:{user_id}",
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ К участнику",
                callback_data=f"admin:member:{user_id}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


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


def cancel_edit_keyboard(back_callback: str = "admin:texts") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="↩️ Отмена", callback_data=back_callback)]
        ]
    )


def stage_messages_keyboard(key: str, messages: list) -> InlineKeyboardMarkup:
    from bot.texts import is_button_key

    rows: list[list[InlineKeyboardButton]] = []
    for index, item in enumerate(messages, start=1):
        mark = "🖼" if getattr(item, "has_media", False) else "💬"
        preview = (getattr(item, "text", "") or "").replace("\n", " ")
        preview = preview[:24] + ("…" if len(preview) > 24 else "")
        delay = int(getattr(item, "delay_after_sec", 0) or 0)
        delay_part = f" · ⏱{delay}с" if delay > 0 and index < len(messages) else ""
        label = f"{mark} {index}. {preview or 'без текста'}{delay_part}"
        message_id = getattr(item, "message_id", None)
        if message_id is None:
            continue
        rows.append(
            [
                InlineKeyboardButton(
                    text=label[:64],
                    callback_data=f"admin:msg:{message_id}",
                )
            ]
        )
    if not is_button_key(key):
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ Добавить сообщение",
                    callback_data=f"admin:add:{key}",
                )
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text="👁 Превью этапа",
                    callback_data=f"admin:preview:{key}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ К текстам", callback_data="admin:texts")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def stage_message_actions_keyboard(
    key: str,
    message_id: int,
    *,
    delay_after_sec: int = 0,
    show_delay: bool = True,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="✏️ Заменить",
                callback_data=f"admin:replace:{message_id}",
            )
        ]
    ]
    if show_delay:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"⏱ Пауза после: {delay_after_sec}с",
                    callback_data=f"admin:delay:{message_id}",
                )
            ]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text="🗑 Удалить",
                    callback_data=f"admin:delmsg:{message_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К этапу",
                    callback_data=f"admin:edit:{key}",
                )
            ],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
