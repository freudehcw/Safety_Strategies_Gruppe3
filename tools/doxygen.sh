#!/usr/bin/env bash

set -e

DOCSDIR=documents/software

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd $REPO_ROOT

mkdir -p ${DOCSDIR}

doxygen ${DOCSDIR}/Doxyfile.pi1
doxygen ${DOCSDIR}/Doxyfile.pi2

if command -v pdflatex >/dev/null 2>&1; then
    make -C ${DOCSDIR}/pi1_host/latex
    cp ${DOCSDIR}/pi1_host/latex/refman.pdf ${DOCSDIR}/pi1_host.pdf

    make -C ${DOCSDIR}/pi2_safety/latex
    cp ${DOCSDIR}/pi2_safety/latex/refman.pdf ${DOCSDIR}/pi2_safety.pdf

    echo "Fertig! PDFs liegen unter ${DOCSDIR}/pi1_host.pdf und ${DOCSDIR}/pi2_safety.pdf"
else
    echo "Warnung: pdflatex nicht gefunden. LaTeX-Quellen wurden erzeugt, PDF-Build übersprungen."
fi
