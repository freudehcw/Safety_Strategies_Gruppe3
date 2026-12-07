#!/usr/bin/env bash
set -e

DOCSDIR="documents/misra"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

mkdir -p ${DOCSDIR}
XML_FILE="${DOCSDIR}/cppcheck-results.xml"
FINDINGS_TEX="${DOCSDIR}/misra-findings.tex"

echo "~~~ Running cppcheck ... ~~~"
cppcheck --xml --xml-version=2 \
         --language=c \
         --std=c11 \
         -D_GNU_SOURCE \
         -DHAVE_BLUEZ \
         --inline-suppr \
         --addon=tools/misra.json \
         --suppress=missingIncludeSystem \
         --suppress=misra-config \
         --suppress=normalCheckLevelMaxBranches \
         -I src/common \
         -I src/pi1_host \
         src/common src/pi1_host tools/mock_pi2 2> "$XML_FILE" || true
echo "DONE! XML file ready at ${XML_FILE}"

echo "~~~ Generating HTML report from Misra XML ~~~"
cppcheck-htmlreport --file="$XML_FILE" \
                    --title="SSM-Demonstrator MISRA Report" \
                    --report-dir=${DOCSDIR}/report-html \
                    --source-dir=.
echo "DONE! HTML report ready at ${DOCSDIR}/report-html/index.html"

echo "~~~ Exporting Misra XML to .tex ~~~"
python3 tools/misra_xml_to_tex.py "$XML_FILE" "$FINDINGS_TEX"
echo "DONE! TeX file ready at ${FINDINGS_TEX}"

if command -v pdflatex >/dev/null 2>&1; then
    echo "~~~ Generating PDFs ~~~"
    # Run twice so longtable column widths and page numbers settle cleanly
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/misra-report.tex >/dev/null
    pdflatex -interaction=nonstopmode -output-directory=${DOCSDIR} ${DOCSDIR}/misra-report.tex >/dev/null
    echo "DONE! Report ready at ${DOCSDIR}/misra-report.pdf"
else
    echo "Warning: pdflatex not found; HTML and .tex generated, PDF skipped."
fi
