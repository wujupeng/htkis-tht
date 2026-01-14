#!/bin/bash
set -e

# Configuration
WORK_DIR="/home/debian/tht_offline_installer"
PROJECT_DIR="/home/debian/tht"
OUTPUT_TAR="/home/debian/tht_offline_installer.tar.gz"

echo "[1/6] Cleaning up previous build..."
rm -rf "$WORK_DIR" "$OUTPUT_TAR"
mkdir -p "$WORK_DIR/debs"
mkdir -p "$WORK_DIR/pypi"
mkdir -p "$WORK_DIR/source"

echo "[2/6] Downloading System Packages (DEB)..."
# Clean apt cache to ensure we grab fresh packages
sudo apt-get clean
sudo apt-get update

# List of required system packages
# Added rsync and net-tools for utility
PKGS="python3-full python3-pip python3-venv default-mysql-server ufw build-essential libssl-dev libffi-dev rsync net-tools"

# Download packages and dependencies
# --reinstall ensures we download them even if currently installed
sudo apt-get install --download-only -y --reinstall $PKGS

# Copy downloaded debs to our package directory
cp /var/cache/apt/archives/*.deb "$WORK_DIR/debs/"

echo "[3/6] Downloading Python Packages (WHL)..."
if [ -f "$PROJECT_DIR/.venv/bin/python" ]; then
    PY_BIN="$PROJECT_DIR/.venv/bin/python"
else
    PY_BIN="python3"
fi
$PY_BIN -m pip download -d "$WORK_DIR/pypi" -r "$PROJECT_DIR/requirements.txt"

echo "[4/6] Copying Source Code..."
# Use tar to copy while excluding unwanted files
cd "$PROJECT_DIR"
tar --exclude='.venv' --exclude='__pycache__' --exclude='logs' --exclude='*.db' --exclude='*.pyc' -cf - . | (cd "$WORK_DIR/source" && tar -xf -)

echo "[5/6] Creating Installation Script..."
cat > "$WORK_DIR/install.sh" << 'EOF'
#!/bin/bash
set -e

INSTALL_DIR="/home/debian/tht"
CURRENT_DIR=$(pwd)

echo "=== Temperature & Humidity Tracker Offline Installer ==="

echo "[1/5] Installing System Dependencies..."
# apt install ./path/*.deb handles dependency ordering automatically
sudo apt-get install -y ./debs/*.deb

echo "[2/5] Configuring System..."
# Setup UFW if not active (allow SSH and App port)
if ! sudo ufw status | grep -q "Status: active"; then
    echo "Configuring Firewall..."
    sudo ufw allow 22/tcp
    sudo ufw allow 27315/tcp
    sudo ufw --force enable
fi

# Setup MySQL
if ! systemctl is-active --quiet mysql; then
    echo "Starting MySQL..."
    sudo systemctl enable mysql
    sudo systemctl start mysql
    # Note: User still needs to configure DB manually or we can add a script for it
    echo "NOTE: Please run 'sudo mysql_secure_installation' manually if this is a fresh install."
fi

echo "[3/5] Deploying Source Code..."
mkdir -p "$INSTALL_DIR"
cp -r source/* "$INSTALL_DIR/"

echo "[4/5] Setting up Python Environment..."
cd "$INSTALL_DIR"
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --no-index --find-links="$CURRENT_DIR/pypi" -r requirements.txt

echo "[5/5] Configuring Service..."
# Update paths in service file if necessary (assuming default /home/debian/tht)
sudo cp scripts/temperature.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable temperature.service
sudo systemctl restart temperature.service

echo "=== Installation Complete! ==="
echo "Access Dashboard at: http://<server-ip>:27315/web/dashboard.html"
EOF

chmod +x "$WORK_DIR/install.sh"

echo "[6/6] Packaging Tarball..."
cd /home/debian
tar -czf "$OUTPUT_TAR" tht_offline_installer

echo "SUCCESS: Package created at $OUTPUT_TAR"
