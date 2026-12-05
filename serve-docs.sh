#!/usr/bin/env bash
set -e

PORT="${1:-8000}"

DOCSDIR="doxygen"

if [ ! -d "${DOCSDIR}/pi1_host/html" ] || [ ! -d "${DOCSDIR}/pi2_safety/html" ]; then
    echo "Dokumentation noch nicht gebaut. Starte zuerst ./doxygen.sh"
    ./doxygen.sh
fi

echo "Webserver läuft auf http://localhost:${PORT}"
echo "Beenden mit Strg+C"
python3 -m http.server "${PORT}" --directory ${DOCSDIR}
