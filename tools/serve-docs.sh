#!/usr/bin/env bash
set -e

DOCSDIR="documents/software"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

PORT="${1:-8000}"

if [ ! -d "${DOCSDIR}/pi1_host/html" ] || [ ! -d "${DOCSDIR}/pi2_safety/html" ]; then
    echo "Dokumentation noch nicht gebaut. Starte zuerst ./doxygen.sh"
    tools/doxygen.sh
fi

echo "Webserver läuft auf http://localhost:${PORT}"
echo "Beenden mit Strg+C"
python3 -m http.server "${PORT}" --directory ${DOCSDIR}
