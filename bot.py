"""Ам Амыч — бот раздач в чате.

Слушает сообщения в целевом чате. С заданным маленьким шансом выбирает
автора сообщения и отправляет в чат фото мишки с подписью-поздравлением.
Все настройки (пауза, текст подписи, фото, шанс) меняются админом на лету
через команды в личке с ботом.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
from pathlib import Path
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import FSInputFile, Message
from aiogram.utils.text_decorations import html_decoration
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", "0"))
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
STATE_PATH = Path(os.getenv("STATE_PATH", "state.json"))
DEFAULT_PHOTO_PATH = os.getenv("DEFAULT_PHOTO_PATH", "bear.jpg")

if not TOKEN:
    raise SystemExit("BOT_TOKEN is not set (edit .env)")
if not TARGET_CHAT_ID:
    raise SystemExit("TARGET_CHAT_ID is not set (edit .env)")
if not OWNER_ID:
    raise SystemExit("OWNER_ID is not set (edit .env)")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("amamych")

DEFAULT_CAPTION = (
    "🎉 {user} получил <b>мишку</b> за активность в чате! 🧸\n\n"
    "🎲 Шанс был: <b>{chance}%</b>"
)

DEFAULTS = {
    "running": True,
    "chance": 0.007,
    "caption": DEFAULT_CAPTION,
    "comment": "",
    "cooldown": 30,
    "photo_file_id": None,
}


class State:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = dict(DEFAULTS)
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                for k, v in loaded.items():
                    if k in DEFAULTS:
                        self.data[k] = v
            except Exception as e:
                log.warning("couldn't read %s: %s", path, e)

    def save(self) -> None:
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def __getitem__(self, k: str): return self.data[k]
    def __setitem__(self, k: str, v) -> None:
        self.data[k] = v
        self.save()


state = State(STATE_PATH)
last_win_at: dict[int, float] = {}

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


def mention(user) -> str:
    name = user.full_name or "друг"
    if user.username:
        return f"@{user.username}"
    return f"<a href='tg://user?id={user.id}'>{name}</a>"


def is_owner(m: Message) -> bool:
    return bool(m.from_user and m.from_user.id == OWNER_ID)


def render_template(template: str, user) -> str:
    return template.format(
        user=mention(user),
        chance=f"{state['chance'] * 100:.2f}",
    )


def message_to_html(msg: Message) -> Optional[str]:
    """Convert a user's message (text or caption + entities, incl. premium
    emojis) into an HTML string the bot can resend verbatim."""
    text = msg.text or msg.caption
    if text is None:
        return None
    entities = msg.entities or msg.caption_entities or []
    return html_decoration.unparse(text, entities)


async def send_prize(chat_id: int, user) -> None:
    caption = render_template(state["caption"], user)
    photo_id = state["photo_file_id"]
    sent: Optional[Message] = None
    if photo_id:
        sent = await bot.send_photo(chat_id, photo=photo_id, caption=caption)
    elif Path(DEFAULT_PHOTO_PATH).exists():
        sent = await bot.send_photo(
            chat_id,
            photo=FSInputFile(DEFAULT_PHOTO_PATH),
            caption=caption,
        )
        if sent.photo:
            state["photo_file_id"] = sent.photo[-1].file_id
    else:
        sent = await bot.send_message(chat_id, caption)

    comment = state["comment"]
    if comment:
        try:
            await bot.send_message(
                chat_id,
                render_template(comment, user),
                reply_to_message_id=sent.message_id if sent else None,
            )
        except Exception as e:
            log.warning("failed to send comment: %s", e)


# ---------- public command (in the chat) ----------

@dp.message(Command("chance"), F.chat.id == TARGET_CHAT_ID)
async def cmd_chance(m: Message) -> None:
    status = "🟢 запущен" if state["running"] else "🔴 на паузе"
    await m.answer(
        f"Ам Амыч {status}\n"
        f"🎲 Шанс на сообщение: <b>{state['chance'] * 100:.3f}%</b>"
    )


# ---------- owner-only commands (in PM with bot) ----------

@dp.message(Command("start", "help"), F.chat.type == "private")
async def cmd_help(m: Message) -> None:
    if not is_owner(m):
        await m.answer("Я раздаю подарки только в своём чате. Пиши в чат.")
        return
    await m.answer(
        "<b>🧸 Ам Амыч — панель владельца</b>\n\n"
        "/status — текущее состояние\n"
        "/pause — поставить раздачи на паузу\n"
        "/resume — возобновить раздачи\n"
        "/setchance <code>0.007</code> — задать шанс (0.007 = 0.7%)\n"
        "/setcooldown <code>30</code> — секунд между выигрышами у одного юзера\n\n"
        "<b>Подпись под фото мишки:</b>\n"
        "/settext <code>текст</code> — задать подпись (HTML)\n"
        "/settext <i>реплаем</i> на сообщение — взять его текст и премиум-эмодзи\n"
        "/showtext — показать и предпросмотреть подпись\n\n"
        "<b>Комментарий под фото (отдельное сообщение-реплай):</b>\n"
        "/setcomment <code>текст</code> или реплаем на сообщение\n"
        "/showcomment — показать и предпросмотреть\n"
        "/clearcomment — убрать комментарий\n\n"
        "Плейсхолдеры в обоих: <code>{user}</code>, <code>{chance}</code>\n\n"
        "<b>Фото:</b>\n"
        "/setphoto — ответь этой командой на фото\n"
        "/resetphoto — вернуться к фото по умолчанию\n\n"
        "<b>Прочее:</b>\n"
        "/raw_emoji_id — ответь на сообщение с премиум-эмодзи, получить ID\n"
        "/testwin — симулировать выигрыш (тебя самого)\n\n"
        "ID твоего чата: <code>{chat}</code>".format(chat=TARGET_CHAT_ID)
    )


@dp.message(Command("status"), F.chat.type == "private")
async def cmd_status(m: Message) -> None:
    if not is_owner(m):
        return
    await m.answer(
        f"Запущен: <b>{'да' if state['running'] else 'нет'}</b>\n"
        f"Шанс: <b>{state['chance'] * 100:.4f}%</b>\n"
        f"Кулдаун: <b>{state['cooldown']}</b> сек\n"
        f"Чат: <code>{TARGET_CHAT_ID}</code>\n"
        f"Фото установлено: <b>{'да' if state['photo_file_id'] else 'нет (дефолтное)'}</b>"
    )


@dp.message(Command("pause"), F.chat.type == "private")
async def cmd_pause(m: Message) -> None:
    if not is_owner(m):
        return
    state["running"] = False
    await m.answer("🔴 Ам Амыч на паузе.")


@dp.message(Command("resume"), F.chat.type == "private")
async def cmd_resume(m: Message) -> None:
    if not is_owner(m):
        return
    state["running"] = True
    await m.answer("🟢 Ам Амыч снова раздаёт.")


@dp.message(Command("setchance"), F.chat.type == "private")
async def cmd_setchance(m: Message, command: CommandObject) -> None:
    if not is_owner(m):
        return
    arg = (command.args or "").strip().replace(",", ".").replace("%", "")
    try:
        value = float(arg)
    except ValueError:
        await m.answer("Нужно число, например <code>/setchance 0.007</code>")
        return
    if value > 1:
        value = value / 100
    if not 0 < value <= 1:
        await m.answer("Шанс должен быть больше 0 и не больше 1.")
        return
    state["chance"] = value
    await m.answer(f"🎲 Новый шанс: <b>{value * 100:.4f}%</b>")


@dp.message(Command("setcooldown"), F.chat.type == "private")
async def cmd_setcooldown(m: Message, command: CommandObject) -> None:
    if not is_owner(m):
        return
    try:
        value = int((command.args or "").strip())
    except ValueError:
        await m.answer("Нужно целое число секунд.")
        return
    if value < 0:
        await m.answer("Не может быть отрицательным.")
        return
    state["cooldown"] = value
    await m.answer(f"⏱ Кулдаун: <b>{value}</b> сек")


async def _apply_template(
    m: Message, command: CommandObject, key: str, label: str
) -> None:
    """Shared /settext and /setcomment logic."""
    text: Optional[str]
    if m.reply_to_message and (m.reply_to_message.text or m.reply_to_message.caption):
        text = message_to_html(m.reply_to_message)
    else:
        text = command.args
    if not text:
        await m.answer(
            f"Пришли текст после команды, либо сделай реплай командой "
            f"<code>/{command.command}</code> на сообщение (можно с "
            "премиум-эмодзи — бот сохранит их как есть).\n\n"
            "Плейсхолдеры: <code>{user}</code>, <code>{chance}</code>"
        )
        return
    try:
        preview = text.format(user=mention(m.from_user), chance="0.70")
    except (KeyError, IndexError) as e:
        await m.answer(f"Ошибка в шаблоне: неизвестный плейсхолдер {e}")
        return
    state[key] = text
    await m.answer(f"✅ {label} обновлён. Превью:")
    await m.answer(preview)


@dp.message(Command("settext"), F.chat.type == "private")
async def cmd_settext(m: Message, command: CommandObject) -> None:
    if not is_owner(m):
        return
    await _apply_template(m, command, "caption", "Подпись")


@dp.message(Command("showtext"), F.chat.type == "private")
async def cmd_showtext(m: Message) -> None:
    if not is_owner(m):
        return
    await m.answer(
        "Текущая подпись (сырой HTML):\n"
        f"<pre>{state['caption'].replace('<', '&lt;').replace('>', '&gt;')}</pre>"
    )
    await m.answer("Превью:")
    await m.answer(render_template(state["caption"], m.from_user))


@dp.message(Command("setcomment"), F.chat.type == "private")
async def cmd_setcomment(m: Message, command: CommandObject) -> None:
    if not is_owner(m):
        return
    await _apply_template(m, command, "comment", "Комментарий")


@dp.message(Command("showcomment"), F.chat.type == "private")
async def cmd_showcomment(m: Message) -> None:
    if not is_owner(m):
        return
    current = state["comment"]
    if not current:
        await m.answer("Комментарий не задан (ничего не отправляется).")
        return
    await m.answer(
        "Текущий комментарий (сырой HTML):\n"
        f"<pre>{current.replace('<', '&lt;').replace('>', '&gt;')}</pre>"
    )
    await m.answer("Превью:")
    await m.answer(render_template(current, m.from_user))


@dp.message(Command("clearcomment"), F.chat.type == "private")
async def cmd_clearcomment(m: Message) -> None:
    if not is_owner(m):
        return
    state["comment"] = ""
    await m.answer("✅ Комментарий убран.")


@dp.message(Command("setphoto"), F.chat.type == "private")
async def cmd_setphoto(m: Message) -> None:
    if not is_owner(m):
        return
    src = m.reply_to_message
    if not src or not src.photo:
        await m.answer("Ответь этой командой на фото.")
        return
    state["photo_file_id"] = src.photo[-1].file_id
    await m.answer("✅ Фото обновлено.")


@dp.message(Command("resetphoto"), F.chat.type == "private")
async def cmd_resetphoto(m: Message) -> None:
    if not is_owner(m):
        return
    state["photo_file_id"] = None
    await m.answer("✅ Вернулся к фото по умолчанию.")


@dp.message(Command("raw_emoji_id"), F.chat.type == "private")
async def cmd_raw_emoji_id(m: Message) -> None:
    if not is_owner(m):
        return
    src = m.reply_to_message
    if not src or not (src.entities or src.caption_entities):
        await m.answer("Ответь этой командой на сообщение с премиум-эмодзи.")
        return
    ents = (src.entities or []) + (src.caption_entities or [])
    ids = [e.custom_emoji_id for e in ents if e.type == "custom_emoji"]
    if not ids:
        await m.answer("В сообщении нет премиум-эмодзи.")
        return
    lines = [f"<code>{i}</code>" for i in ids]
    await m.answer(
        "Найденные custom_emoji_id:\n" + "\n".join(lines) + "\n\n"
        "Используй в /settext как "
        "<code>&lt;tg-emoji emoji-id=\"ID\"&gt;🧸&lt;/tg-emoji&gt;</code>"
    )


@dp.message(Command("testwin"), F.chat.type == "private")
async def cmd_testwin(m: Message) -> None:
    if not is_owner(m):
        return
    try:
        await send_prize(TARGET_CHAT_ID, m.from_user)
        await m.answer("✅ Отправил тестовый выигрыш в чат.")
    except Exception as e:
        await m.answer(f"Ошибка: <code>{e}</code>")


# ---------- the giveaway itself ----------

@dp.message()
async def on_chat_message(m: Message) -> None:
    if m.chat.id != TARGET_CHAT_ID:
        return
    if not state["running"]:
        return
    if not m.from_user or m.from_user.is_bot:
        return
    if random.random() >= state["chance"]:
        return
    user_id = m.from_user.id
    now = asyncio.get_event_loop().time()
    if now - last_win_at.get(user_id, 0.0) < state["cooldown"]:
        return
    try:
        await send_prize(m.chat.id, m.from_user)
        last_win_at[user_id] = now
    except Exception as e:
        log.exception("failed to send prize: %s", e)


async def main() -> None:
    me = await bot.get_me()
    log.info(
        "bot @%s started; chat=%s owner=%s chance=%.4f%%",
        me.username, TARGET_CHAT_ID, OWNER_ID, state["chance"] * 100,
    )
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
