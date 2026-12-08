#!/bin/bash
# setup_docs.sh - Installiert Abhaengigkeiten fuer den LaTeX-Dokumentationsbuild
# und den lokalen C-Simulations-/Test-Build auf Entwicklungsrechnern
# (Fedora, openSUSE, Debian/Ubuntu).
#
# Aufruf: ./tools/setup_docs.sh
set -euo pipefail

echo "=== SSM Dev- & Dokumentations-Setup ==="

# Pruefung auf Immutable OS (Fedora Silverblue / Kinoite / MicroOS)
if command -v rpm-ostree >/dev/null 2>&1 && [ ! -f /run/.containerenv ]; then
    echo "Immutable Linux-System erkannt (rpm-ostree)."
    echo "Bitte fuehre dieses Skript innerhalb einer Toolbox aus:"
    echo "  toolbox enter"
    echo "  ./tools/setup_docs.sh"
    exit 1
fi

if command -v dnf >/dev/null 2>&1; then
    echo "=> Fedora / RHEL-basiertes System erkannt."
    sudo dnf install -y \
        gcc \
        gcc-c++ \
        cmake \
        make \
        openssl-devel \
        texlive-scheme-medium \
        texlive-babel-german \
        texlive-booktabs \
        texlive-tabularx \
        texlive-longtable \
        texlive-enumitem \
        texlive-fancyhdr \
        texlive-float \
        texlive-geometry \
        texlive-hyperref \
        texlive-xcolor \
        texlive-collection-fontsrecommended

elif command -v zypper >/dev/null 2>&1; then
    echo "=> openSUSE-basiertes System erkannt."
    sudo zypper install -y \
        gcc \
        gcc-c++ \
        cmake \
        make \
        libopenssl-devel \
        texlive-scheme-medium \
        texlive-babel-german \
        texlive-booktabs \
        texlive-tabularx \
        texlive-longtable \
        texlive-enumitem \
        texlive-fancyhdr \
        texlive-float \
        texlive-geometry \
        texlive-hyperref \
        texlive-xcolor

elif command -v apt-get >/dev/null 2>&1; then
    echo "=> Debian / Ubuntu-basiertes System erkannt."
    sudo apt-get update
    sudo apt-get install -y --no-install-recommends \
        build-essential \
        cmake \
        libssl-dev \
        texlive-latex-base \
        texlive-latex-recommended \
        texlive-latex-extra \
        texlive-lang-german \
        texlive-fonts-recommended

else
    echo "Unbekannter Paketmanager. Bitte manuell installieren:" >&2
    echo "  - C-Compiler (gcc/clang), CMake, Make, OpenSSL-Header" >&2
    echo "  - TeX Live (pdflatex, babel-german, booktabs, tabularx, longtable, geometry, fancyhdr, hyperref, xcolor, enumitem, float)" >&2
    exit 1
fi

echo ""
echo "Dev- & Doku-Setup abgeschlossen."
