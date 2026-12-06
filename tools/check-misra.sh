#!/usr/bin/env bash
set -e

DOCSDIR="documents/misra"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

mkdir -p ${DOCSDIR}
XML_FILE="${DOCSDIR}/cppcheck-results.xml"
FINDINGS_TEX="${DOCSDIR}/misra-findings.tex"

cppcheck --xml --xml-version=2 \
         --std=c11 \
         --inline-suppr \
         --addon=tools/misra.json \
         --suppress=missingIncludeSystem \
         --suppress=misra-config \
         -I src/common \
         src/common src/pi1_host src/pi2_safety 2> "$XML_FILE" || true

cppcheck-htmlreport --file="$XML_FILE" \
                    --title="SSM-Demonstrator MISRA Report" \
                    --report-dir=${DOCSDIR} \
                    --source-dir=.

python3 tools/misra_xml_to_tex.py "$XML_FILE" "$FINDINGS_TEX"

if command -v pdflatex >/dev/null 2>&1; then
    # Run twice so longtable column widths and page numbers settle cleanly
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/misra-report.tex >/dev/null
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/misra-report.tex >/dev/null
    echo "Done! Reports ready at ${DOCSDIR}"
else
    echo "Warning: pdflatex not found; HTML and .tex generated, PDF skipped."
fi
