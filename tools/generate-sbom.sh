#!/usr/bin/env bash
set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

DOCSDIR="documents/sbom"
SBOM_JSON="${DOCSDIR}/sbom.cdx.json"
SBOM_HTML="${DOCSDIR}/report-html/index.html"
SBOM_TEX="${DOCSDIR}/sbom-findings.tex"
SBOM_PDF="${DOCSDIR}/sbom-report.pdf"

mkdir -p "${DOCSDIR}/report-html"

echo "~~~ Basis-Scan (GitHub Actions / Manifeste) ~~~"
syft dir:. \
     --exclude "./documents/**" \
     --exclude "./.git/**" \
     --exclude "./build/**" \
     --source-name "SSM-Demonstrator" \
     --source-version "1.0.0" \
     -o cyclonedx-json="$SBOM_JSON"

echo "~~~ Suche CMake-Binaries ~~~"
BINARIES=()
BUILD_DIR=""
for candidate_dir in build cmake-build-debug cmake-build-release out; do
    if [ -d "$candidate_dir" ]; then
        [ -z "$BUILD_DIR" ] && BUILD_DIR="$candidate_dir"
        while IFS= read -r -d '' file; do
            if file "$file" | grep -q "ELF.*executable"; then
                BINARIES+=("$file")
            fi
        done < <(find "$candidate_dir" -maxdepth 3 -path "*/CMakeFiles" -prune -o -type f -executable -print0)
    fi
done

echo "~~~ Update SBOM mit CMake-, Tools- und Doku-Abhängigkeiten ~~~"
python3 tools/sbom_enrich.py "$SBOM_JSON" "${BUILD_DIR:-build}" "${BINARIES[@]}"

echo "~~~ Generiere HTML- und LaTeX-Report ~~~"
python3 tools/sbom_json_to_reports.py "$SBOM_JSON" "$SBOM_HTML" "$SBOM_TEX"

if command -v pdflatex >/dev/null 2>&1; then
    echo "~~~ Generiere SBOM PDF ~~~"
    pdflatex -interaction=nonstopmode -output-directory="$DOCSDIR" ${DOCSDIR}/sbom-report.tex >/dev/null
    pdflatex -interaction=nonstopmode -output-directory="$DOCSDIR" ${DOCSDIR}/sbom-report.tex >/dev/null
    rm -f "${DOCSDIR}"/*.aux "${DOCSDIR}"/*.log "${DOCSDIR}"/*.out
    echo "Fertig! Reports bereit unter $SBOM_HTML und $SBOM_PDF"
fi
