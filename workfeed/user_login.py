"""Interactive Telethon login for the Premium user that posts to the channel.

Usage on VPS (from /root/workbot):
  source .venv/bin/activate
  python -m workfeed.user_login

Needs in .env:
  WORKFEED_TG_API_ID=
  WORKFEED_TG_API_HASH=
  WORKFEED_TG_SESSION_PATH=data/workfeed_user  (optional)
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient


def main() -> None:
    load_dotenv()
    api_id = (os.getenv("WORKFEED_TG_API_ID") or "").strip()
    api_hash = (os.getenv("WORKFEED_TG_API_HASH") or "").strip()
    if not api_id or not api_hash:
        print(
            "В .env укажи WORKFEED_TG_API_ID и WORKFEED_TG_API_HASH\n"
            "(взять на https://my.telegram.org → API development tools)."
        )
        sys.exit(1)

    session_path = Path(
        os.getenv("WORKFEED_TG_SESSION_PATH", "data/workfeed_user")
    ).expanduser()
    session_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Сессия: {session_path}")
    print("Войди аккаунтом с Telegram Premium, который админ канала.")
    client = TelegramClient(str(session_path), int(api_id), api_hash)

    async def _run() -> None:
        await client.start()
        me = await client.get_me()
        print(
            f"OK: вошли как {me.first_name} "
            f"(@{me.username or '—'}) id={me.id}"
        )
        print("Перезапусти green-workfeed — посты пойдут с премиум-эмодзи.")
        await client.disconnect()

    asyncio.run(_run())


if __name__ == "__main__":
    main()
