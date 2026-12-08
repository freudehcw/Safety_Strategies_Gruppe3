# Dokumentations- & Sicherheitsanalyse-Workflow (SafetyDemonstrator)

Dieses Repository erzeugt vollautomatisch **SBOM- & CVE-Berichte**, **MISRA-C:2012-Analysen**, **statische Codeanalysen (Cppcheck)** sowie **Doxygen-API-Dokumentationen** als HTML-Seiten, eigenständige PDFs und einbindbare LaTeX-Fragmente (`.tex`).

![Architektur-Übersicht der Dokumentations-Pipeline](pipeline-overview.jpeg)

---

## 1. Übersicht der Skripte (`tools/`)

| Skript | Ausführungsort | Aufgabe | Erzeugte Artefakte |
| :--- | :--- | :--- | :--- |
| `tools/generate-sbom.sh pi1` | **Raspberry Pi 1** | Baut `pi1_app`, erfasst OS/Kernel, `ldd`-Libs, Includes & Toolchain | `documents/sbom/sbom.cdx.pi1.json` |
| `tools/generate-sbom.sh pi2` | **Raspberry Pi 2** | Baut `pi2_app`, erfasst OS/Kernel, `pigpio`/`OpenSSL`/`BlueZ` & Toolchain | `documents/sbom/sbom.cdx.pi2.json` |
| `tools/generate-sbom.sh docs` | **Client / CI** | Baut `mock_pi2`, scannt Tools/Docs, prüft Pi-JSONs mit **Grype** auf CVEs | `sbom.cdx.docs.json`, `sbom-findings-*.tex`, `sbom-report.pdf`, `report-html/` |
| `tools/check-misra.sh` | **Client / CI** | Prüft `src/common`, `src/pi1_host` & `tools/mock_pi2` gegen MISRA-C:2012 | `documents/misra/misra-findings.tex`, `misra-report.pdf`, `report-html/` |
| `tools/check-static.sh` | **Client / CI** | Statische C11-Analyse über **alle** 4 Quellordner (inkl. `src/pi2_safety`) | `documents/cppcheck/cppcheck-findings.tex`, `cppcheck-report.pdf`, `report-html/` |
| `tools/doxygen.sh` | **Client / CI** | Erzeugt die Quellcode- & Architektur-Dokumentation | `documents/doxygen/html/` |
| `tools/serve-docs.sh` | **Client** | Startet lokalen Webserver mit Übersichtsseite aller HTML- & PDF-Reports | `http://localhost:8080` |

---

## 2. Voraussetzungen

### Auf den Zielsystemen (Raspberry Pi 1 & Pi 2)
* `cmake`, `gcc`, `make`, `python3`, `curl`, `dpkg-query` (Standard unter Raspberry Pi OS)
* `syft` (wird bei Bedarf automatisch nach `~/.local/bin` heruntergeladen)

### Auf dem Analyse-Client (z. B. Fedora Toolbox, Ubuntu, CI)
* **Build & Analyse:** `cmake`, `gcc`, `make`, `python3`, `cppcheck`, `cppcheck-htmlreport`, `doxygen`, `graphviz`
* **SBOM & CVE:** `syft` und `grype` (werden automatisch nach `~/.local/bin` installiert)
* **LaTeX / PDF:** `pdflatex` inklusive der Pakete `array`, `booktabs`, `longtable`, `seqsplit`, `babel-german`

---

## 3. Schritt-für-Schritt-Ablauf

### Schritt 1: SBOM-Daten auf Pi 1 und Pi 2 erfassen
Auf dem jeweiligen Raspberry Pi per SSH im Repository-Verzeichnis ausführen:

```bash
# Auf Raspberry Pi 1 (Host / Bedienung):
./tools/generate-sbom.sh pi1
git add documents/sbom/sbom.cdx.pi1.json
git commit -m "chore(sbom): update Pi 1 CycloneDX SBOM"
git push

# Auf Raspberry Pi 2 (Safety / Steuerung):
./tools/generate-sbom.sh pi2
git add documents/sbom/sbom.cdx.pi2.json
git commit -m "chore(sbom): update Pi 2 CycloneDX SBOM"
git push
```
