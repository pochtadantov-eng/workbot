"""Default copy for each bot stage. Admins can override these in the database."""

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

SOURCE_QUESTION = "Откуда вы узнали о нас?"

APPLICATION_FORM_INTRO = "Заполните анкету ниже 👇"

APPLICATION_FORM = (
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
    "✅ Ваша заявка одобрена!\n"
    "\n"
    "Администрация скоро свяжется с вами."
)

REJECTED = (
    "❌ К сожалению, ваша заявка отклонена.\n"
    "\n"
    "Вы можете попробовать позже."
)

CANCELLED = "Заявка отменена. Нажмите /start, чтобы начать снова."

NEED_TEXT = "Пожалуйста, ответьте текстом."

TEXT_KEYS: dict[str, tuple[str, str]] = {
    "welcome": ("Приветствие /start", WELCOME),
    "apply_button": ("Текст кнопки «подать заявку»", APPLY_BUTTON),
    "source_question": ("Вопрос «Откуда узнали»", SOURCE_QUESTION),
    "application_form_intro": ("Текст перед анкетой", APPLICATION_FORM_INTRO),
    "application_form": ("Сама анкета", APPLICATION_FORM),
    "application_success": ("После отправки заявки", APPLICATION_SUCCESS),
    "already_submitted": ("Повторный /start", ALREADY_SUBMITTED),
    "accepted": ("Сообщение при принятии", ACCEPTED),
    "rejected": ("Сообщение при отклонении", REJECTED),
}
