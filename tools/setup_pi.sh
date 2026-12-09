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

echo "Installiere Build-Tools, OpenSSL, BlueZ und I2C-Tools..."
apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    pkg-config \
    libssl-dev \
    libbluetooth-dev \
    i2c-tools \
    bluetooth \
    bluez

# pigpio (nur Pi 2, nur Raspberry Pi 4B oder aelter; auf dem Pi 5 laeuft pigpio nicht).
# Raspberry Pi OS "Trixie" hat kein pigpio-Paket mehr: dann aus dem Quellcode bauen.
PIGPIO_VERSION="79"
if apt-cache show libpigpio-dev >/dev/null 2>&1; then
    echo "Installiere pigpio aus den Paketquellen..."
    apt-get install -y --no-install-recommends libpigpio-dev pigpio
elif [ -e /usr/local/lib/libpigpio.so ]; then
    echo "pigpio ist bereits aus dem Quellcode installiert (/usr/local/lib/libpigpio.so)."
else
    echo "Kein pigpio-Paket verfuegbar: baue pigpio v${PIGPIO_VERSION} aus dem Quellcode..."
    apt-get install -y --no-install-recommends wget ca-certificates
    BUILD_DIR="$(mktemp -d)"
    wget -q -O "${BUILD_DIR}/pigpio.tar.gz" \
        "https://github.com/joan2937/pigpio/archive/refs/tags/v${PIGPIO_VERSION}.tar.gz"
    tar xzf "${BUILD_DIR}/pigpio.tar.gz" -C "${BUILD_DIR}"
    make -C "${BUILD_DIR}/pigpio-${PIGPIO_VERSION}"
    # "make install" scheitert am Ende beim Python-Modul; die C-Bibliothek ist dann
    # schon installiert. Daher Ergebnis ueber die Bibliothek selbst pruefen.
    make -C "${BUILD_DIR}/pigpio-${PIGPIO_VERSION}" install || true
    ldconfig
    rm -rf "${BUILD_DIR}"
    if [ ! -e /usr/local/lib/libpigpio.so ]; then
        echo "Fehler: pigpio konnte nicht installiert werden." >&2
        exit 1
    fi
fi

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

# systemd darf den Hardware-Watchdog nicht selbst belegen, sonst kann pi2_app
# /dev/watchdog nicht oeffnen (Raspberry Pi OS "Trixie": RuntimeWatchdogSec=1min).
WATCHDOG_CONF="/etc/systemd/system.conf.d/ssm-watchdog.conf"
if [ ! -e "$WATCHDOG_CONF" ]; then
    echo "Gebe den Hardware-Watchdog fuer pi2_app frei ($WATCHDOG_CONF)..."
    mkdir -p /etc/systemd/system.conf.d
    printf '[Manager]\nRuntimeWatchdogSec=0\n' > "$WATCHDOG_CONF"
    systemctl daemon-reexec
fi

if [ ! -e /dev/i2c-1 ]; then
    echo "HINWEIS (nur Pi 1): /dev/i2c-1 nicht gefunden. Fuer das LCD I2C via raspi-config aktivieren."
fi

echo ""
echo "Setup abgeschlossen."
echo "Naechster Schritt: Schluessel erzeugen mit 'sudo ./tools/gen_psk.sh' (oder von anderem Pi kopieren)."
