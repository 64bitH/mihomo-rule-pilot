#!/usr/bin/env bash
set -euo pipefail

# Mihomo Rule Pilot - systemd Installer for Debian / Ubuntu / Linux
if [ "$(id -u)" -ne 0 ]; then
  echo "Please run as root (sudo bash install.sh)" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_BIN="/usr/local/bin/mihomo-rule-api.py"
CONFIG_DIR="/etc/mihomo-rule-pilot"
CONFIG_FILE="${CONFIG_DIR}/config.yaml"

echo "[1/4] Checking Python3 & PyYAML..."
if ! python3 -c "import yaml" 2>/dev/null; then
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq && apt-get install -y -qq python3-yaml
  else
    pip3 install --break-system-packages pyyaml || pip3 install pyyaml
  fi
fi

echo "[2/4] Installing backend script..."
install -m 755 "${SCRIPT_DIR}/mihomo_rule_api.py" "${INSTALL_BIN}"

echo "[3/4] Preparing config file..."
mkdir -p "${CONFIG_DIR}"
if [ ! -f "${CONFIG_FILE}" ]; then
  cp "${SCRIPT_DIR}/config.example.yaml" "${CONFIG_FILE}"
  echo "Created ${CONFIG_FILE} — please edit it to match your Mihomo setup."
else
  echo "Keeping existing ${CONFIG_FILE}."
fi

echo "[4/4] Enabling systemd service..."
cat >/etc/systemd/system/mihomo-rule-pilot.service <<EOF
[Unit]
Description=Mihomo Rule Pilot API Service
After=network-online.target mihomo.service
Wants=network-online.target

[Service]
Type=simple
User=root
Environment=MRP_CONFIG=${CONFIG_FILE}
ExecStart=/usr/bin/python3 ${INSTALL_BIN}
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now mihomo-rule-pilot.service
sleep 1
systemctl --no-pager status mihomo-rule-pilot.service | head -n 15
echo "Done! Test with: curl http://127.0.0.1:9091/api/health"
