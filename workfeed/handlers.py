from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from workfeed.config import Settings
from workfeed.keyboards import (
    BTN_INTERVAL,
    BTN_LIMITS,
    BTN_PAUSE,
    BTN_POST_NOW,
    BTN_RESUME,
    BTN_STATUS,
    BTN_TEMPLATE,
    BTN_USER_LIMITS,
    BTN_VIP_AMOUNTS,
    BTN_VIP_DAILY,
    BTN_WORKER_AMOUNTS,
    admin_reply_keyboard,
)
from workfeed.scheduler import AutoPoster
from workfeed.states import WorkfeedSettings
from workfeed.store import WorkfeedStore
from workfeed.templates import POST_TEMPLATE, WELCOME, load_usernames

router = Router(name="workfeed")


def _is_admin(message_user, settings: Settings) -> bool:
    if message_user is None:
        return False
    return settings.is_admin(message_user.id, message_user.username)


async def _require_admin(message: Message, settings: Settings) -> bool:
    if _is_admin(message.from_user, settings):
        return True
    await message.answer(
        "Это отдельный бот ворк-ленты. Доступ только у админов GREEN PROJECT."
    )
    return False


def _parse_two_ints(text: str) -> tuple[int, int] | None:
    parts = (text or "").replace(",", " ").split()
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    await state.clear()
    if not await _require_admin(message, settings):
        return
    await message.answer(
        WELCOME.format(
            channel=settings.channel_id,
            auto="включён" if settings.auto_post and not poster.paused else "на паузе",
            min_m=store.interval_min_minutes,
            max_m=store.interval_max_minutes,
        ),
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("post"))
@router.message(F.text == BTN_POST_NOW)
async def post_now(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    if message.bot is None:
        return
    try:
        text = await poster.publish_once(message.bot)
    except Exception as exc:  # noqa: BLE001
        await message.answer(
            "❌ Не удалось отправить.\n"
            f"<code>{type(exc).__name__}: {exc}</code>",
            parse_mode="HTML",
            reply_markup=admin_reply_keyboard(paused=poster.paused),
        )
        return
    await message.answer(
        "✅ Ушло в канал:\n\n" + text,
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("pause"))
@router.message(F.text == BTN_PAUSE)
async def pause_auto(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    poster.paused = True
    await message.answer(
        "⏸ Авто-постинг на паузе.",
        reply_markup=admin_reply_keyboard(paused=True),
    )


@router.message(Command("resume"))
@router.message(F.text == BTN_RESUME)
async def resume_auto(
    message: Message, settings: Settings, poster: AutoPoster
) -> None:
    if not await _require_admin(message, settings):
        return
    poster.paused = False
    if message.bot is not None:
        poster.start(message.bot)
    await message.answer(
        "▶️ Авто-постинг снова работает.",
        reply_markup=admin_reply_keyboard(paused=False),
    )


@router.message(Command("status"))
@router.message(F.text == BTN_STATUS)
async def status(
    message: Message,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    state = "⏸ пауза" if poster.paused else "▶️ активен"
    body = store.status_text(load_usernames())
    await message.answer(
        f"ℹ️ <b>Ворк-бот</b> · авто: {state}\n"
        f"Канал: <code>{settings.channel_id}</code>\n\n"
        f"{body}",
        parse_mode="HTML",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("interval"))
@router.message(F.text == BTN_INTERVAL)
async def ask_interval(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_interval)
    await message.answer(
        "⏱ Сейчас интервал "
        f"<b>{store.interval_min_minutes}–{store.interval_max_minutes}</b> мин.\n"
        "\n"
        "Пришли два числа — мин и макс минут между постами.\n"
        "Пример: <code>30 60</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_interval)
async def set_interval(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parsed = _parse_two_ints(message.text or "")
    if parsed is None:
        await message.answer("Нужно два числа, например: <code>40 90</code>", parse_mode="HTML")
        return
    lo, hi = parsed
    store.set_interval(lo, hi)
    await state.clear()
    await message.answer(
        f"✅ Интервал обновлён: {store.interval_min_minutes}–"
        f"{store.interval_max_minutes} мин между постами.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("limits"))
@router.message(F.text == BTN_LIMITS)
async def ask_default_limits(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_default_limits)
    await message.answer(
        "📊 <b>Дневной лимит воркеров</b> (маленькие/средние профиты):\n"
        f"сейчас <b>{store.default_limits.min_usd}–{store.default_limits.max_usd} $</b>/день.\n"
        "\n"
        "Пришли мин и макс $/день.\n"
        "Пример: <code>100 800</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_default_limits)
async def set_default_limits(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parsed = _parse_two_ints(message.text or "")
    if parsed is None:
        await message.answer("Нужно два числа, например: <code>100 800</code>", parse_mode="HTML")
        return
    lo, hi = parsed
    store.set_default_limits(lo, hi)
    await state.clear()
    await message.answer(
        f"✅ День воркеров: {store.default_limits.min_usd}–"
        f"{store.default_limits.max_usd} $/день.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("vipdaily"))
@router.message(F.text == BTN_VIP_DAILY)
async def ask_vip_daily(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_vip_daily)
    await message.answer(
        "💎 <b>Дневной лимит VIP</b> (ты + куратор, огромные профиты):\n"
        f"сейчас <b>{store.vip_daily.min_usd}–{store.vip_daily.max_usd} $</b>/день.\n"
        "\n"
        "Пришли мин и макс $/день.\n"
        "Пример: <code>3000 20000</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_vip_daily)
async def set_vip_daily(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parsed = _parse_two_ints(message.text or "")
    if parsed is None:
        await message.answer(
            "Нужно два числа, например: <code>3000 20000</code>", parse_mode="HTML"
        )
        return
    lo, hi = parsed
    store.set_vip_daily(lo, hi)
    await state.clear()
    await message.answer(
        f"✅ День VIP: {store.vip_daily.min_usd}–{store.vip_daily.max_usd} $/день.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("vipamounts"))
@router.message(F.text == BTN_VIP_AMOUNTS)
async def ask_vip_amounts(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_vip_amounts)
    await message.answer(
        "💎 <b>Сумма одного поста VIP</b> (ты + куратор):\n"
        f"сейчас <b>{store.vip_amounts.min_usd}–{store.vip_amounts.max_usd} $</b> за пост.\n"
        "\n"
        "Пришли мин и макс $ за один ворк.\n"
        "Пример: <code>1200 8000</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_vip_amounts)
async def set_vip_amounts(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parsed = _parse_two_ints(message.text or "")
    if parsed is None:
        await message.answer(
            "Нужно два числа, например: <code>1200 8000</code>", parse_mode="HTML"
        )
        return
    lo, hi = parsed
    store.set_vip_amounts(lo, hi)
    await state.clear()
    await message.answer(
        f"✅ Суммы VIP: {store.vip_amounts.min_usd}–{store.vip_amounts.max_usd} $ за пост.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("workeramounts"))
@router.message(F.text == BTN_WORKER_AMOUNTS)
async def ask_worker_amounts(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_worker_amounts)
    await message.answer(
        "👥 <b>Сумма одного поста воркеров</b> "
        "(@pavlik_chernovorec, @danuton, @Claps555 и дальше):\n"
        f"сейчас <b>{store.worker_amounts.min_usd}–{store.worker_amounts.max_usd} $</b> "
        "за пост (маленькие/средние).\n"
        "\n"
        "Пришли мин и макс $ за один ворк.\n"
        "Пример: <code>40 280</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_worker_amounts)
async def set_worker_amounts(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parsed = _parse_two_ints(message.text or "")
    if parsed is None:
        await message.answer(
            "Нужно два числа, например: <code>40 280</code>", parse_mode="HTML"
        )
        return
    lo, hi = parsed
    store.set_worker_amounts(lo, hi)
    await state.clear()
    await message.answer(
        f"✅ Суммы воркеров: {store.worker_amounts.min_usd}–"
        f"{store.worker_amounts.max_usd} $ за пост.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


@router.message(Command("userlimit"))
@router.message(F.text == BTN_USER_LIMITS)
async def ask_user_limits(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_user_limits)
    await message.answer(
        "👤 Лимит для конкретного юзернейма (перебивает VIP/воркер день).\n"
        "Формат: <code>@username мин макс</code>\n"
        "Пример: <code>@danuton 50 500</code>",
        parse_mode="HTML",
    )


@router.message(WorkfeedSettings.waiting_user_limits)
async def set_user_limits(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    parts = (message.text or "").replace(",", " ").split()
    if len(parts) != 3:
        await message.answer(
            "Нужно: <code>@username мин макс</code>", parse_mode="HTML"
        )
        return
    username, a, b = parts
    try:
        lo, hi = int(a), int(b)
    except ValueError:
        await message.answer("Мин и макс должны быть числами.")
        return
    store.set_user_limits(username, lo, hi)
    lim = store.limits_for(username)
    await state.clear()
    await message.answer(
        f"✅ {username if username.startswith('@') else '@'+username}: "
        f"{lim.min_usd}–{lim.max_usd} $/день.",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )


def _template_html_from_message(message: Message) -> str:
    """Keep premium/custom emoji as <tg-emoji>, plus bold/links/etc."""
    plain = (message.text or "").strip()
    if not plain:
        raise ValueError("empty")
    if plain.casefold() in {"сброс", "reset", "default"}:
        return POST_TEMPLATE
    # html_text rebuilds entities (including custom_emoji_id) as Telegram HTML.
    body = (message.html_text or "").strip()
    if not body:
        raise ValueError("empty")
    return body


@router.message(Command("template"))
@router.message(F.text == BTN_TEMPLATE)
async def ask_template(
    message: Message, state: FSMContext, settings: Settings, store: WorkfeedStore
) -> None:
    if not await _require_admin(message, settings):
        return
    await state.set_state(WorkfeedSettings.waiting_template)
    await message.answer(
        "📝 <b>Шаблон сообщения о ворке</b>\n"
        "\n"
        "Пришли новый текст целиком — как в канале.\n"
        "Премиум-эмодзи и форматирование сохраняются.\n"
        "\n"
        "Плейсхолдеры:\n"
        "<code>{username}</code> — воркер\n"
        "<code>{direction}</code> — направление\n"
        "<code>{amount}</code> — сумма\n"
        "<code>{profit}</code> — профит (70/30 или просто сумма для тебя/куратора)\n"
        "<code>{worker_amount}</code> / <code>{curator_amount}</code> — $ доли\n"
        "<code>{curator}</code> — куратор\n"
        "\n"
        "Сброс на дефолт: <code>сброс</code>\n"
        "\n"
        "Сейчас шаблон выглядит так ↓",
        parse_mode="HTML",
    )
    await message.answer(
        store.post_template,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@router.message(WorkfeedSettings.waiting_template)
async def set_template(
    message: Message,
    state: FSMContext,
    settings: Settings,
    poster: AutoPoster,
    store: WorkfeedStore,
) -> None:
    if not await _require_admin(message, settings):
        return
    try:
        raw = _template_html_from_message(message)
    except ValueError:
        await message.answer("Пришли текст шаблона или <code>сброс</code>.", parse_mode="HTML")
        return
    try:
        store.set_post_template(raw)
    except ValueError as exc:
        await message.answer(f"❌ {exc}")
        return
    await state.clear()
    await message.answer(
        "✅ Шаблон сохранён (премиум-эмодзи на месте). Так уйдёт в канал ↓",
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )
    await message.answer(
        store.post_template,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=admin_reply_keyboard(paused=poster.paused),
    )
