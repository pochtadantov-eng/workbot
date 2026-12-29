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


def format_caption(user) -> str:
    return state["caption"].format(
        user=mention(user),
        chance=f"{state['chance'] * 100:.2f}",
    )


async def send_prize(chat_id: int, user) -> None:
    caption = format_caption(user)
    photo_id = state["photo_file_id"]
    if photo_id:
        await bot.send_photo(chat_id, photo=photo_id, caption=caption)
        return
    if Path(DEFAULT_PHOTO_PATH).exists():
        sent = await bot.send_photo(
            chat_id,
            photo=FSInputFile(DEFAULT_PHOTO_PATH),
            caption=caption,
        )
        if sent.photo:
            state["photo_file_id"] = sent.photo[-1].file_id
        return
    await bot.send_message(chat_id, caption)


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
        "/setcooldown <code>30</code> — секунд между выигрышами у одного юзера\n"
        "/settext <code>текст</code> — сменить подпись под фото\n"
        "   плейсхолдеры: <code>{user}</code>, <code>{chance}</code>\n"
        "   поддерживается HTML и премиум-эмодзи:\n"
        "   <code>&lt;tg-emoji emoji-id=\"5368324170671202286\"&gt;🧸&lt;/tg-emoji&gt;</code>\n"
        "/showtext — показать текущую подпись\n"
        "/setphoto — ответь этой командой на фото, чтобы оно стало призом\n"
        "/resetphoto — вернуться к фото по умолчанию\n"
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


@dp.message(Command("settext"), F.chat.type == "private")
async def cmd_settext(m: Message, command: CommandObject) -> None:
    if not is_owner(m):
        return
    text = command.args
    if not text:
        await m.answer(
            "Отправь текст после команды. Пример:\n"
            "<code>/settext 🎉 {user} получил мишку! Шанс: {chance}%</code>\n\n"
            "Премиум-эмодзи вставляй как:\n"
            "<code>&lt;tg-emoji emoji-id=\"ID\"&gt;🧸&lt;/tg-emoji&gt;</code>\n"
            "ID премиум-эмодзи узнаёшь, переслав сообщение с ним в @ShowJsonBot "
            "или через /raw_emoji_id (ответь им на сообщение с премиум-эмодзи)."
        )
        return
    try:
        test = text.format(user="@test", chance="0.7")
    except (KeyError, IndexError) as e:
        await m.answer(f"Ошибка в шаблоне: неизвестный плейсхолдер {e}")
        return
    state["caption"] = text
    await m.answer("✅ Подпись обновлена. Вот как она будет выглядеть:")
    await m.answer(test)


@dp.message(Command("showtext"), F.chat.type == "private")
async def cmd_showtext(m: Message) -> None:
    if not is_owner(m):
        return
    await m.answer(
        "Текущий шаблон (сырой):\n"
        f"<pre>{state['caption'].replace('<', '&lt;').replace('>', '&gt;')}</pre>"
    )
    await m.answer("Превью:")
    await m.answer(format_caption(m.from_user))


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

@dp.message(
    F.chat.id == TARGET_CHAT_ID
    & (F.text | F.sticker | F.photo | F.animation | F.voice | F.video | F.document)
    & ~F.from_user.is_bot
)
async def on_chat_message(m: Message) -> None:
    if not state["running"]:
        return
    if not m.from_user:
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
