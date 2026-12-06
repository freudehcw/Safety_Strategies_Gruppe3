#!/usr/bin/env bash
set -e

DOCSDIR="documents/sbom"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

mkdir -p ${DOCSDIR}/report-html
SBOM_JSON="${DOCSDIR}/sbom.cdx.json"
SBOM_HTML="${DOCSDIR}/report-html/index.html"
SBOM_TEX="${DOCSDIR}/sbom-findings.tex"

if ! command -v syft >/dev/null 2>&1; then
    echo "Error: 'syft' is not installed"
    echo "Installation: curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sudo sh -s -- -b /usr/local/bin"
    exit 1
fi

echo "~~~ Generate CycloneDX SBOM ~~~"
syft dir:. \
     --exclude "./docs/**" \
     --exclude "./.git/**" \
     --source-name "SSM-Demonstrator" \
     --source-version "1.0.0" \
     -o cyclonedx-json="$SBOM_JSON"
echo "DONE! SBOM json available at ${SBOM_JSON}"

echo "~~~ Generate html report ~~~"
python3 tools/sbom_json_to_reports.py "$SBOM_JSON" "$SBOM_HTML" "$SBOM_TEX"
echo "DONE! HTML report available at ${SBOM_HTML}"

if command -v pdflatex >/dev/null 2>&1; then
    echo "~~~ Compiling SBOM PDF ~~~"
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/sbom-report.tex >/dev/null
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/sbom-report.tex >/dev/null
    rm -f ${DOCSDIR}/*.aux ${DOCSDIR}/*.log ${DOCSDIR}/*.out
    echo "DONE! SBOM report available at ${SBOM_HTML}"
else
    echo "WARNING: pdflatex not found. PDF generation is skipped"
fi
