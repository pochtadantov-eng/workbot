"""Default post templates for channel work reports."""

WELCOME = (
    "📢 <b>GREEN PROJECT — ворк-лента</b>\n"
    "\n"
    "Этот бот публикует посты о ворках ребят в канал команды.\n"
    "\n"
    "Жми <b>Сделать пост</b> или отправь фото/текст с подписью."
)

POST_HINT = (
    "✍️ Пришли пост для канала:\n"
    "\n"
    "• текст\n"
    "• или фото / видео с подписью\n"
    "\n"
    "Можно сразу в формате:\n"
    "<code>@username — $150 Heleket</code>\n"
    "\n"
    "Отмена: /cancel"
)

PREVIEW_PREFIX = "👁 Превью — так уйдёт в канал:\n\n"

DEFAULT_CAPTION = (
    "💰 <b>ВОРК</b>\n"
    "\n"
    "{body}"
)


def format_work_post(body: str) -> str:
    text = (body or "").strip()
    if not text:
        return "💰 <b>ВОРК</b>"
    # If admin already started with emoji/HTML, keep as-is.
    if text.startswith("💰") or text.startswith("<"):
        return text
    return DEFAULT_CAPTION.format(body=text)
