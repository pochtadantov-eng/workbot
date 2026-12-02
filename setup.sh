#!/usr/bin/env bash
set -euo pipefail

echo "==> GREEN PROJECT bot setup"

if [[ $EUID -ne 0 ]]; then
  echo "Запусти от root (в VNC обычно уже root)."
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git

APP_DIR="/root/workbot"
if [[ -d "$APP_DIR/.git" ]]; then
  cd "$APP_DIR"
  git fetch --all
  git checkout cursor/green-project-recruit-bot-f4b8 || git checkout main
  git pull || true
else
  git clone https://github.com/pochtadantov-eng/workbot.git "$APP_DIR"
  cd "$APP_DIR"
  git checkout cursor/green-project-recruit-bot-f4b8 || true
fi

python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -r requirements.txt

if [[ ! -f .env ]]; then
  cp .env.example .env
fi

if grep -q "replace-with-your-telegram-bot-token" .env || ! grep -q "^BOT_TOKEN=.\+" .env; then
  echo
  read -r -p "Вставь BOT_TOKEN от @BotFather: " TOKEN
  TOKEN="${TOKEN//$'\r'/}"
  if [[ -z "$TOKEN" ]]; then
    echo "Токен пустой. Остановка."
    exit 1
  fi
  sed -i "s|^BOT_TOKEN=.*|BOT_TOKEN=${TOKEN}|" .env
fi

cat >/etc/systemd/system/green-bot.service <<'EOF'
[Unit]
Description=GREEN PROJECT Telegram bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/root/workbot
ExecStart=/root/workbot/.venv/bin/python -m bot.main
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now green-bot.service

echo
echo "Готово. Бот запущен."
echo "Проверка: systemctl status green-bot --no-pager"
echo "Логи:     journalctl -u green-bot -f"
echo "Потом открой бота в Telegram и нажми /start"
