"""Default copy for each bot stage. Admins can override these in the database."""

from bot.member_texts import BUTTON_TEXT_KEYS, MENU_TEXT_KEYS

WELCOME = (
    "📈 ОТКРЫТ НАБОР В КОМАНДУ «GREEN PROJECT»\n"
    "\n"
    "НАПРАВЛЕНИЕ:\n"
    "\n"
    "- Heleket REF\n"
    "- XROCKET | Cryptobot\n"
    "- Binance\n"
    "- Яндекс\n"
    "- Майнинг\n"
    "\n"
    "✅ ЧТО МЫ ПРЕДЛАГАЕМ:\n"
    "\n"
    "→ Обучение с самого нуля\n"
    "→ Поддержка личного куратора на каждом этапе\n"
    "→ Выход на сумашедший доход"
)

APPLY_BUTTON = "подать заявку"

APPLICATION_FORM = (
    "Заполните анкету ниже 👇\n"
    "\n"
    "1) Возраст\n"
    "2) Сколько времени готов уделять?\n"
    "3) есть ли опыт?\n"
    "\n"
    "❗️ Если ты школьник, который просто зашел просто почитать "
    "и ничего не делать а также не имеет кэша на мелкие расходники "
    "то не подавай заявку"
)

APPLICATION_SUCCESS = (
    "✉️ Заявка успешно отправлена\n"
    "\n"
    "Пожалуйста, ожидайте подтверждения вашей заявки."
)

ALREADY_SUBMITTED = (
    "🕊 Ваша заявка уже была отправлена\n"
    "\n"
    "Пожалуйста, ожидайте когда Администрация рассмотрит Вашу заявку "
    "и примет решение. (Это занимает обычно не более часа.)"
)

ACCEPTED = (
    "🎉 Добро пожаловать в команду!\n"
    "Ваша заявка одобрена ✅\n"
    "\n"
    "1️⃣ Жми /start для вызова меню"
)

REJECTED = (
    "❌ К сожалению, ваша заявка отклонена.\n"
    "\n"
    "Вы можете попробовать позже."
)

CANCELLED = "Заявка отменена. Нажмите /start, чтобы начать снова."

NEED_TEXT = "Пожалуйста, ответьте текстом."

INCOMPLETE_ANSWERS = (
    "❌ Вы ответили не на все вопросы.\n"
    "\n"
    "Нужно 3 строки:\n"
    "1) Возраст\n"
    "2) Сколько времени готовы уделять\n"
    "3) Есть ли опыт\n"
    "\n"
    "Отправьте анкету ещё раз."
)

TEXT_KEYS: dict[str, tuple[str, str]] = {
    "welcome": ("Приветствие /start", WELCOME),
    "apply_button": ("Кнопка: подать заявку", APPLY_BUTTON),
    "application_form": ("Анкета", APPLICATION_FORM),
    "application_success": ("После отправки заявки", APPLICATION_SUCCESS),
    "already_submitted": ("Повторный /start", ALREADY_SUBMITTED),
    "accepted": ("Сообщение при принятии", ACCEPTED),
    "rejected": ("Сообщение при отклонении", REJECTED),
}
TEXT_KEYS.update(MENU_TEXT_KEYS)
TEXT_KEYS.update(BUTTON_TEXT_KEYS)

# Stages that are single-line button labels (no media / multi-message).
BUTTON_KEYS: frozenset[str] = frozenset({"apply_button", *BUTTON_TEXT_KEYS})


def is_button_key(key: str) -> bool:
    return key in BUTTON_KEYS
