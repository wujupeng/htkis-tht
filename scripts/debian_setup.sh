#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/home/debian/Temperature"
ENV_FILE="/etc/temperature.env"
SERVICE_FILE="/etc/systemd/system/temperature.service"
PORT="27315"
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-Htkis&0011}"
MYSQL_APP_USER="${MYSQL_APP_USER:-admin}"
MYSQL_APP_PASSWORD="${MYSQL_APP_PASSWORD:-admin888}"
MYSQL_DB="${MYSQL_DB:-Temperature}"
MYSQL_VERSION="${MYSQL_VERSION:-8.4}"
OPEN_PORTS="${OPEN_PORTS:-22 80 8080 27315 3306}"

echo "[1/8] Create app directory"
sudo mkdir -p "$APP_DIR"
sudo chown -R debian:debian "$APP_DIR"

echo "[2/8] Install dependencies"
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv python3-pip ufw wget gnupg lsb-release
echo "[2.1/8] Install MySQL ${MYSQL_VERSION} APT repo (if available)"
if ! dpkg -l | grep -q mysql-apt-config; then
  wget -q https://dev.mysql.com/get/mysql-apt-config_0.8.31-1_all.deb -O /tmp/mysql-apt-config.deb || true
  if [ -f /tmp/mysql-apt-config.deb ]; then
    sudo DEBIAN_FRONTEND=noninteractive dpkg -i /tmp/mysql-apt-config.deb || true
    sudo apt-get update || true
  fi
fi
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y mysql-server

echo "[3/8] Setup Python venv and install requirements"
cd "$APP_DIR"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install pymysql cryptography

echo "[4/8] Configure MySQL"
sudo systemctl enable mysql || true
sudo systemctl start mysql || true
if sudo test -f /etc/mysql/mysql.conf.d/mysqld.cnf; then
  if ! sudo grep -q "^bind-address" /etc/mysql/mysql.conf.d/mysqld.cnf; then
    echo "bind-address = 0.0.0.0" | sudo tee -a /etc/mysql/mysql.conf.d/mysqld.cnf >/dev/null
  else
    sudo sed -i "s/^bind-address.*/bind-address = 0.0.0.0/g" /etc/mysql/mysql.conf.d/mysqld.cnf
  fi
fi
sudo systemctl restart mysql || true

set +e
sudo mysql -e "ALTER USER 'root'@'localhost' IDENTIFIED WITH caching_sha2_password BY '${MYSQL_ROOT_PASSWORD}';" 2>/dev/null
set -e
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" -e "CREATE DATABASE IF NOT EXISTS ${MYSQL_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" -e "CREATE USER IF NOT EXISTS '${MYSQL_APP_USER}'@'%' IDENTIFIED WITH caching_sha2_password BY '${MYSQL_APP_PASSWORD}';"
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" -e "GRANT ALL PRIVILEGES ON ${MYSQL_DB}.* TO '${MYSQL_APP_USER}'@'%'; FLUSH PRIVILEGES;"

echo "[5/8] Configure environment file"
if [ ! -f "$ENV_FILE" ]; then
  sudo tee "$ENV_FILE" >/dev/null <<EOF
STRICT_DB=1
BASE_URL=http://192.168.65.201/data/th
DATABASE_URL=mysql+pymysql://${MYSQL_APP_USER}:${MYSQL_APP_PASSWORD}@localhost:3306/${MYSQL_DB}
SECRET_KEY=$(python - <<PYS
import secrets
print(secrets.token_urlsafe(32))
PYS
)
SAMPLING_INTERVAL_SECONDS=10
ACCESS_TOKEN_EXPIRE_MINUTES=120
EOF
fi
sudo chmod 600 "$ENV_FILE"

echo "[6/8] Install systemd service"
sudo cp "$APP_DIR/scripts/temperature.service" "$SERVICE_FILE"
sudo systemctl daemon-reload
sudo systemctl enable temperature.service

echo "[7/8] Open firewall ports"
sudo ufw --force enable || true
for p in ${OPEN_PORTS}; do
  sudo ufw allow "${p}/tcp" || true
done

echo "[8/8] Start service"
sudo systemctl restart temperature.service
sleep 2
sudo systemctl status --no-pager temperature.service || true

echo "Done. Visit http://<server_ip>:$PORT/web/index.html"
