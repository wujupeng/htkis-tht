#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/home/$USER/Temperature}"
PORT="${PORT:-8000}"
STRICT_DB="${STRICT_DB:-0}"
BASE_URL="${BASE_URL:-http://192.168.65.201/data/th}"
DATABASE_URL="${DATABASE_URL:-sqlite:///./data.db}"

mkdir -p "${HOME}/.config/systemd/user"
cp "${APP_DIR}/scripts/temperature-user.service" "${HOME}/.config/systemd/user/temperature-user.service"

cat > "${HOME}/.config/temperature.env" <<EOF
STRICT_DB=${STRICT_DB}
BASE_URL=${BASE_URL}
DATABASE_URL=${DATABASE_URL}
SECRET_KEY=$(python - <<PYS
import secrets
print(secrets.token_urlsafe(32))
PYS
)
SAMPLING_INTERVAL_SECONDS=10
ACCESS_TOKEN_EXPIRE_MINUTES=120
EOF

systemctl --user daemon-reload
systemctl --user enable temperature-user.service
systemctl --user restart temperature-user.service
loginctl enable-linger || true
echo "User service installed. Visit http://<server_ip>:${PORT}/web/index.html"
