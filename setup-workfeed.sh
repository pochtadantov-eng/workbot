#!/usr/bin/env bash
# Install / refresh the workfeed channel bot as systemd service green-workfeed.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Запусти от root."
  exit 1
fi

APP_DIR="${APP_DIR:-/root/workbot}"
cd "$APP_DIR"

if [[ ! -f .env ]]; then
  echo "Нет $APP_DIR/.env — сначала настрой recruit-бота."
  exit 1
fi

if ! grep -q '^WORKFEED_BOT_TOKEN=.\+' .env; then
  echo "В .env укажи WORKFEED_BOT_TOKEN=… (токен второго бота из @BotFather)"
  exit 1
fi
if ! grep -q '^WORKFEED_CHANNEL_ID=.\+' .env; then
  echo "В .env укажи WORKFEED_CHANNEL_ID=@channel или -100…"
  exit 1
fi

python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -r requirements.txt

cat >/etc/systemd/system/green-workfeed.service <<EOF
[Unit]
Description=GREEN PROJECT workfeed channel bot
After=network.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
EnvironmentFile=${APP_DIR}/.env
ExecStart=${APP_DIR}/.venv/bin/python -m workfeed
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now green-workfeed.service
echo "OK: systemctl status green-workfeed --no-pager"
systemctl status green-workfeed --no-pager || true
