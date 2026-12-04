# GREEN PROJECT — Telegram бот набора

Бот принимает заявки в команду «GREEN PROJECT» по сценарию `/start` → кнопка «подать заявку» → источник → анкета.

## Сценарий

1. `/start` — приветствие и кнопка **подать заявку**
2. Бот спрашивает: «Откуда вы узнали о нас?»
3. После ответа показывает форму (возраст, время, опыт)
4. После отправки анкеты: «Заявка успешно отправлена»
5. Повторный `/start` — «Ваша заявка уже была отправлена»

## Самый простой запуск с телефона (без VPS)

1. Создай бота у [@BotFather](https://t.me/BotFather) → скопируй токен.
2. Открой [render.com](https://render.com) → Sign up через GitHub.
3. **New +** → **Background Worker** → выбери репозиторий `workbot`.
4. Runtime: **Docker** (или укажи start command: `python -m bot.main`).
5. Environment → добавь `BOT_TOKEN` = токен из BotFather.
6. **Create / Deploy**.
7. В Telegram открой бота → `/start`.

VPS и консоль для этого не нужны.

## Запуск на своём сервере / ПК

1. Создайте бота у [@BotFather](https://t.me/BotFather) и скопируйте токен.
2. Установите зависимости:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Настройте окружение:

```bash
cp .env.example .env
# впишите BOT_TOKEN=...
# опционально ADMIN_CHAT_ID=ваш_telegram_id — заявки будут пересылаться админу
```

4. Запустите:

```bash
python -m bot.main
```

Или одной командой на Linux VPS: `bash setup.sh`

## Тесты

```bash
pytest
```

## Админка

Админы задаются через `ADMIN_IDS` / `ADMIN_USERNAMES` в `.env`.

В боте команда `/admin`:
- смотреть и принимать / отклонять заявки
- менять тексты каждого этапа (эмодзи можно)

Новые заявки сразу приходят админу с кнопками ✅ / ❌.

## Данные

Заявки хранятся в SQLite (`data/applications.db` по умолчанию), по одной на `user_id`.

## Ворк-лента — ОТДЕЛЬНЫЙ бот → ДРУГОЙ канал

`python -m workfeed` — это **не** бот набора. У него свой токен и свой канал.

Он сам (по таймеру) шлёт в канал **одинаковые** посты по шаблону.  
Меняются только: юзернейм, направление, сумма, время.

1. Создай **нового** бота у [@BotFather](https://t.me/BotFather) (не тот, что набор).
2. Возьми **другой** канал, добавь этого бота админом с правом постить.
3. В `.env`:

```bash
WORKFEED_BOT_TOKEN=...токен второго бота...
WORKFEED_CHANNEL_ID=@other_channel   # или -100…
WORKFEED_AUTO_POST=1
WORKFEED_INTERVAL_MIN_MINUTES=40
WORKFEED_INTERVAL_MAX_MINUTES=90
WORKFEED_USERNAMES=@kopimastera,@Taynodaro
WORKFEED_DIRECTIONS=Heleket REF,XROCKET | Cryptobot,Яндекс
```

4. Запуск рядом с ботом набора:

```bash
python -m workfeed
# на VPS:
bash setup-workfeed.sh   # systemd: green-workfeed
```

5. В личке с ворк-ботом: `/start` — статус, **Пост сейчас**, пауза/авто.
