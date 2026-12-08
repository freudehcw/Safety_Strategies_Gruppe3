#!/bin/bash
# setup_pi.sh - Installiert alle Systemabhaengigkeiten fuer Pi 1 und Pi 2
# unter Raspberry Pi OS / Debian (apt).
#
# Aufruf: sudo ./tools/setup_pi.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Fehler: Bitte als root ausfuehren (sudo ./tools/setup_pi.sh)." >&2
    exit 1
fi

if ! command -v apt-get >/dev/null 2>&1; then
    echo "Fehler: apt-get nicht gefunden. Dieses Skript ist fuer Raspberry Pi OS / Debian gedacht." >&2
    exit 1
fi

echo "=== SSM Raspberry Pi Setup ==="
echo "Aktualisiere Paketlisten..."
apt-get update

echo "Installiere Build-Tools, OpenSSL, BlueZ, pigpio und I2C-Tools..."
apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    pkg-config \
    libssl-dev \
    libbluetooth-dev \
    libpigpio-dev \
    pigpio \
    i2c-tools \
    bluetooth \
    bluez

echo "Pruefe Systemkonfiguration..."
# pigpiod darf nicht parallel als Daemon laufen, da pi2_app pigpio direkt initialisiert
if systemctl is-active --quiet pigpiod 2>/dev/null; then
    echo "Hinweis: Stoppe laufenden pigpiod-Dienst (pi2_app steuert GPIO direkt)..."
    systemctl stop pigpiod
    systemctl disable pigpiod || true
fi

if [ ! -e /dev/watchdog ]; then
    echo "WARNUNG: /dev/watchdog nicht gefunden. Bitte 'dtparam=watchdog=on' in /boot/firmware/config.txt aktivieren."
fi

if [ ! -e /dev/i2c-1 ]; then
    echo "HINWEIS (nur Pi 1): /dev/i2c-1 nicht gefunden. Fuer das LCD I2C via raspi-config aktivieren."
fi

echo ""
echo "Setup abgeschlossen."
echo "Naechster Schritt: Schluessel erzeugen mit 'sudo ./tools/gen_psk.sh' (oder von anderem Pi kopieren)."
