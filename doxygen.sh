#!/usr/bin/env bash

set -e

DOCSDIR=doxygen

mkdir -p doxygen

doxygen Doxyfile.pi1
doxygen Doxyfile.pi2

if command -v pdflatex >/dev/null 2>&1; then
    make -C ${DOCSDIR}/pi1_host/latex
    cp ${DOCSDIR}/pi1_host/latex/refman.pdf ${DOCSDIR}/pi1_host.pdf

    make -C ${DOCSDIR}/pi2_safety/latex
    cp ${DOCSDIR}/pi2_safety/latex/refman.pdf ${DOCSDIR}/pi2_safety.pdf

    echo "Fertig! PDFs liegen unter docs/bin1.pdf und docs/bin2.pdf"
else
    echo "Warnung: pdflatex nicht gefunden. LaTeX-Quellen wurden erzeugt, PDF-Build übersprungen."
fi
