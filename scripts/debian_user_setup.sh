#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/home/$USER/Temperature}"
PORT="${PORT:-27315}"
STRICT_DB="${STRICT_DB:-0}"
BASE_URL="${BASE_URL:-http://192.168.65.201/data/th}"
DATABASE_URL="${DATABASE_URL:-sqlite:///./data.db}"

echo "[user] App dir: ${APP_DIR}"
mkdir -p "${APP_DIR}"
cd "${APP_DIR}"

if [ ! -d ".venv" ]; then
  echo "[user] Create venv"
  python3 -m venv .venv
fi
echo "[user] Install deps"
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo "[user] Write env file"
cat > "${APP_DIR}/temperature.env" <<EOF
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
PORT=${PORT}
EOF

echo "[user] Start service (nohup)"
mkdir -p "${APP_DIR}/logs"
nohup "${APP_DIR}/.venv/bin/python" -m uvicorn server.main:app --host 0.0.0.0 --port "${PORT}" > "${APP_DIR}/logs/user-service.out" 2>&1 &
echo "[user] Running. Visit http://<server_ip>:${PORT}/web/index.html"
