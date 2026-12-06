#!/usr/bin/env bash
set -e

DOCSDIR="documents"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

PORT="${1:-8000}"

if [ ! -d "${DOCSDIR}/software/pi1_host/html" ] || [ ! -d "${DOCSDIR}/software/pi2_safety/html" ]; then
    echo "Dokumentation noch nicht gebaut. Starte zuerst ./doxygen.sh"
    tools/doxygen.sh
fi

if [ ! -f "${DOCSDIR}/misra/misra-report.pdf" ]; then
    echo "Misra Report noch nicht gebaut. Starte zuerst ./check-misra.sh"
    tools/check-misra.sh
fi

if [ ! -f "${DOCSDIR}/sbom/sbom-report.pdf" ] || [ ! -f "${DOCSDIR}/sbom/report-html/index.html" ]; then
    echo "SBOM-Report fehlt. Starte ./tools/generate-sbom.sh ..."
    tools/generate-sbom.sh
fi

echo "Webserver läuft auf http://localhost:${PORT}"
echo "Beenden mit Strg+C"
python3 -m http.server "${PORT}" --directory ${DOCSDIR}
