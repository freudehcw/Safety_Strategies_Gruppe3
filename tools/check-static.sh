#!/usr/bin/env bash
set -e

DOCSDIR="documents/static-analysis"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

mkdir -p "${DOCSDIR}"
XML_FILE="${DOCSDIR}/cppcheck-results.xml"
FINDINGS_TEX="${DOCSDIR}/cppcheck-findings.tex"

echo "~~~ Running cppcheck (static analysis across all sources) ... ~~~"
cppcheck --xml --xml-version=2 \
         --language=c \
         --std=c11 \
         --enable=warning,style,performance,portability \
         -D_GNU_SOURCE \
         -DHAVE_BLUEZ \
         --inline-suppr \
         --suppress=missingIncludeSystem \
         --suppress=normalCheckLevelMaxBranches \
         -I src/common \
         -I src/pi1_host \
         -I src/pi2_safety \
         src/common src/pi1_host src/pi2_safety tools/mock_pi2 2> "$XML_FILE" || true
echo "DONE! XML file ready at ${XML_FILE}"

echo "~~~ Generating HTML report from Cppcheck XML ~~~"
cppcheck-htmlreport --file="$XML_FILE" \
                    --title="SSM-Demonstrator Statische Code-Analyse (Cppcheck)" \
                    --report-dir="${DOCSDIR}/report-html" \
                    --source-dir=.
echo "DONE! HTML report ready at ${DOCSDIR}/report-html/index.html"

echo "~~~ Exporting Cppcheck XML to .tex ~~~"
python3 tools/cppcheck_xml_to_tex.py "$XML_FILE" "$FINDINGS_TEX"
echo "DONE! TeX file ready at ${FINDINGS_TEX}"

if command -v pdflatex >/dev/null 2>&1; then
    echo "~~~ Generating PDFs ~~~"
    pdflatex -interaction=nonstopmode -output-directory="${DOCSDIR}" "${DOCSDIR}/static-analysis-report.tex" >/dev/null
    pdflatex -interaction=nonstopmode -output-directory="${DOCSDIR}" "${DOCSDIR}/static-analysis-report.tex" >/dev/null
    rm -f "${DOCSDIR}"/*.aux "${DOCSDIR}"/*.log "${DOCSDIR}"/*.out
    echo "DONE! Report ready at ${DOCSDIR}/cppcheck-report.pdf"
else
    echo "Warning: pdflatex not found; HTML and .tex generated, PDF skipped."
fi
