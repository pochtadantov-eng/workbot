#!/usr/bin/env bash
# One-shot installer for Am Amych bot on a Debian/Ubuntu VPS (as root).
# Usage: curl -sSL https://raw.githubusercontent.com/pochtadantov-eng/workbot/claude/affectionate-pascal-4chrjj/install.sh | bash
set -euo pipefail

INSTALL_DIR="/opt/amamych"
REPO_URL="https://github.com/pochtadantov-eng/workbot.git"
REPO_BRANCH="claude/affectionate-pascal-4chrjj"
SERVICE="amamych"

need_root() {
  if [[ $EUID -ne 0 ]]; then
    echo "run as root (or via sudo)" >&2
    exit 1
  fi
}

ask() {
  local var="$1" prompt="$2" value="${!1:-}"
  value="${value// /}"
  while [[ -z "$value" ]]; do
    read -rp "$prompt: " value < /dev/tty || true
    value="${value// /}"
  done
  printf -v "$var" '%s' "$value"
}

main() {
  need_root

  echo "==> installing system packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq python3 python3-venv python3-pip git curl

  echo
  echo "==> enter three values from BotFather / @userinfobot"
  ask BOT_TOKEN "BOT_TOKEN (123456:AA...)"
  ask TARGET_CHAT_ID "TARGET_CHAT_ID (например -1001234567890)"
  ask OWNER_ID "OWNER_ID (твой user_id)"

  echo
  echo "==> fetching sources into $INSTALL_DIR"
  if [[ -d "$INSTALL_DIR/.git" ]]; then
    git -C "$INSTALL_DIR" fetch --quiet origin "$REPO_BRANCH"
    git -C "$INSTALL_DIR" checkout --quiet "$REPO_BRANCH"
    git -C "$INSTALL_DIR" reset --hard --quiet "origin/$REPO_BRANCH"
  else
    git clone --quiet --branch "$REPO_BRANCH" "$REPO_URL" "$INSTALL_DIR"
  fi

  echo "==> python venv + dependencies"
  python3 -m venv "$INSTALL_DIR/.venv"
  "$INSTALL_DIR/.venv/bin/pip" install --quiet --upgrade pip
  "$INSTALL_DIR/.venv/bin/pip" install --quiet -r "$INSTALL_DIR/requirements.txt"

  echo "==> writing $INSTALL_DIR/.env"
  cat > "$INSTALL_DIR/.env" <<EOF
BOT_TOKEN=$BOT_TOKEN
TARGET_CHAT_ID=$TARGET_CHAT_ID
OWNER_ID=$OWNER_ID
STATE_PATH=$INSTALL_DIR/state.json
DEFAULT_PHOTO_PATH=$INSTALL_DIR/bear.jpg
EOF
  chmod 600 "$INSTALL_DIR/.env"

  if [[ ! -f "$INSTALL_DIR/bear.jpg" ]]; then
    echo
    echo "!! $INSTALL_DIR/bear.jpg нет — положи фото мишки по этому пути"
    echo "   (scp с телефона, wget <url>, или задай в ЛС боту /setphoto)"
  fi

  echo "==> installing systemd unit"
  cat > "/etc/systemd/system/${SERVICE}.service" <<EOF
[Unit]
Description=Am Amych Telegram giveaway bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$INSTALL_DIR
EnvironmentFile=$INSTALL_DIR/.env
ExecStart=$INSTALL_DIR/.venv/bin/python $INSTALL_DIR/bot.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

  systemctl daemon-reload
  systemctl enable --now "$SERVICE"
  sleep 2
  systemctl --no-pager status "$SERVICE" | head -12 || true

  echo
  echo "==> готово. последние 20 строк лога:"
  journalctl -u "$SERVICE" -n 20 --no-pager || true
  echo
  echo "следи за логом:   journalctl -u $SERVICE -f"
  echo "перезапуск:       systemctl restart $SERVICE"
  echo "обновление:       cd $INSTALL_DIR && git pull && systemctl restart $SERVICE"
}

main "$@"
