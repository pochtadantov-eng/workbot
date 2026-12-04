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
    '<tg-emoji emoji-id="6016963510536250171">👤</tg-emoji> <b>Псевдоним:</b> '
    "<code>{nickname}</code>\n"
    "<b>———————————————</b>\n"
    '<tg-emoji emoji-id="6014919574254788325">🪪</tg-emoji> <b>ID:</b> '
    "<code>{user_id}</code>\n"
    '<tg-emoji emoji-id="6017138599173037405">📅</tg-emoji> <b>Дата входа:</b> '
    "<code>{joined_at}</code>\n"
    "<b>———————————————</b>\n"
    '<tg-emoji emoji-id="6014897257604718305">💰</tg-emoji> <b>Заработано:</b> '
    "<code>{earned}$</code>\n"
    '<tg-emoji emoji-id="6014913999387239193">💵</tg-emoji> <b>Профит:</b> '
    "тебе <code>{percent}%</code> · куратор <code>30%</code>\n"
    "🧑‍🏫 <b>Куратор:</b> <code>@Taynodaro</code>\n"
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
