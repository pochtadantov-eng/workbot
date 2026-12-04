"""Default copy and labels for the accepted-member menu."""

MAIN_MENU = (
    "✅ <b>Главное меню</b>\n"
    "\n"
    "👤 <b>Профиль</b> — личный кабинет / статистика / кошельки\n"
    "📂 <b>Направления</b> — офферы, домены, мои ссылки и мануалы\n"
    "📝 <b>Помощь</b> — контакты поддержки команды\n"
    "📢 <b>Канал</b> / 👥 <b>Группа</b> — сообщество команды"
)

PROFILE_TEMPLATE = (
    "👤 <b>Псевдоним:</b> {nickname}\n"
    "🌌 <b>ID:</b> {user_id}\n"
    "📅 <b>Дата входа:</b> {joined_at}\n"
    "⚗️ <b>Заработано:</b> {earned}$\n"
    "💸 <b>Процент:</b> {percent}%\n"
    "💳 <b>Пополнения (ворк):</b>\n"
    "{topups}\n"
    "\n"
    "🔗 <b>Ваша ссылка для приглашения:</b>\n"
    "{ref_link}"
)

DIRECTIONS_MENU = (
    "📁 <b>Работа</b>\n"
    "\n"
    "Выберите раздел:\n"
    "Снизу кнопки направлений."
)

HELP_MENU = (
    "📞 <b>Контакты команды:</b>\n"
    "\n"
    "Снизу кнопки."
)

# Reply keyboard labels
BTN_PROFILE = "👤 Профиль"
BTN_DIRECTIONS = "📂 Направления"
BTN_HELP = "📝 Помощь"
BTN_CHANNEL = "📢 Канал"
BTN_GROUP = "👥 Группа"

# Inline
BTN_BACK = "⬅️ Назад"
BTN_SHARE_PROFILE = "🔗 Поделиться профилем"
BTN_OPEN_CHANNEL = "Перейти в канал"
BTN_OPEN_GROUP = "Перейти в группу"

DIRECTIONS = (
    ("heleket", "Heleket REF"),
    ("xrocket", "XROCKET | Cryptobot"),
    ("binance", "Binance"),
    ("yandex", "Яндекс"),
    ("mining", "Майнинг"),
)

CONTACTS = (
    ("papanya", "Папаня"),
    ("curator", "Куратор"),
    ("vbiver", "Вбивер"),
)

MENU_TEXT_KEYS: dict[str, tuple[str, str]] = {
    "main_menu": ("Главное меню участника", MAIN_MENU),
    "profile": ("Профиль участника", PROFILE_TEMPLATE),
    "directions": ("Направления", DIRECTIONS_MENU),
    "help": ("Помощь / контакты", HELP_MENU),
}

# Single-line button labels editable from admin (emoji + text).
BUTTON_TEXT_KEYS: dict[str, tuple[str, str]] = {
    "btn_profile": ("Кнопка: Профиль", BTN_PROFILE),
    "btn_directions": ("Кнопка: Направления", BTN_DIRECTIONS),
    "btn_help": ("Кнопка: Помощь", BTN_HELP),
    "btn_channel": ("Кнопка: Канал", BTN_CHANNEL),
    "btn_group": ("Кнопка: Группа", BTN_GROUP),
    "btn_back": ("Кнопка: Назад", BTN_BACK),
    "btn_share_profile": ("Кнопка: Поделиться профилем", BTN_SHARE_PROFILE),
    "btn_open_channel": ("Кнопка: Перейти в канал", BTN_OPEN_CHANNEL),
    "btn_open_group": ("Кнопка: Перейти в группу", BTN_OPEN_GROUP),
}
BUTTON_TEXT_KEYS.update(
    {
        f"btn_dir_{key}": (f"Кнопка направления: {title}", title)
        for key, title in DIRECTIONS
    }
)
BUTTON_TEXT_KEYS.update(
    {
        f"btn_contact_{key}": (f"Кнопка контакта: {title}", title)
        for key, title in CONTACTS
    }
)

DEFAULT_LINKS: dict[str, str] = {
    "channel": "https://t.me/",
    "group": "https://t.me/",
    "dir_heleket": "https://t.me/",
    "dir_xrocket": "https://t.me/",
    "dir_binance": "https://t.me/",
    "dir_yandex": "https://t.me/",
    "dir_mining": "https://t.me/",
    "contact_papanya": "https://t.me/",
    "contact_curator": "https://t.me/",
    "contact_vbiver": "https://t.me/",
}
