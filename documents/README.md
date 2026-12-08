# Dokumentationssystem – Safe Speed Monitoring (SSM)

Dieses Verzeichnis bündelt die Projektdokumentation des Demonstrators:
* **`software/`:** High-Level-Architektur (Markdown) sowie die Doxygen-Konfigurationen und HTML-Ausgaben (`software/pi1_host/html/`, `software/pi2_safety/html/`).
* **`misra/` und `static-analysis`:** Cppcheck Analysen als LaTeX-Dokumente, jeweils standalone PDFs vorhanden.
* **`sbom/`:** Die komplette SBOM-Analyse als LaTeX und `.json` Files nach dem CycloneDX Standard, standalone PDF vorhanden.
* **`designdoc-safety/`:** Verbindliches Gesamtdesign und Soll-Ist-Abgleich als LaTeX-Dokument (`Campus26_Gruppe3_Designdokument.pdf`).
* **`designdoc-security/`:** Security-Analysen als LaTeX-Dokument (`Campus26_Gruppe3_Security.pdf`).
* **`vorgaben/`:** Aufgabenstellung und verpflichtende MISRA-C:2012-Richtlinien der Lehrveranstaltung.

![Architektur-Übersicht der Dokumentations-Pipeline](pipeline-overview.jpeg)

---

## 1. Lokale Übersichtsseite und Vorschau (`index.html`)

Da Browser lokale Suchindizes und Frames über `file://` blockieren und `python3 -m http.server` Markdown-Dateien nur als Rohtext ausliefert, werden die High-Level-Markdowns für die lokale Web-Ansicht nach HTML konvertiert und über `documents/index.html` bereitgestellt.

### Vorschau starten
1. **Doxygen- und Markdown-HTML-Seiten erzeugen:**
   ```bash
   cd documents/software
   doxygen Doxyfile.pi1
   doxygen Doxyfile.pi2
   mkdir -p html
   for f in *.md; do
     pandoc "$f" -f markdown -t html5 --standalone --embed-resources -o "html/${f%.md}.html"
   done
   ```

2. **Lokalen Webserver starten:**
   ```bash
   tools/serve-docs.sh
   ```

3. **Übersichtsseite im Browser öffnen:**
   `http://localhost:8080/index.html` verlinkt alle Dokumente zentral:
   * **High-Level-Doku (HTML):** `software/html/README.html` (sowie `abweichungen.html`, `pi1_*.html`, `pi2_*.html`)
   * **Doxygen Pi 1 (`pi1_host`):** `software/pi1_host/html/index.html`
   * **Doxygen Pi 2 (`pi2_safety`):** `software/pi2_safety/html/index.html`
   * **Designdokument (PDF):** `designdoc-safety/Campus26_Gruppe3_Designdokument.pdf`

---

## 2. Gesamter Dokumentations-Workflow und Prüfungen (Checks)

### Schritt 1: Systemabhängigkeiten installieren
Auf Entwicklungsrechnern (Fedora, openSUSE, Debian/Ubuntu) installiert das Setup-Skript alle Werkzeuge für LaTeX, Doxygen und Pandoc:
```bash
./tools/setup_docs.sh
```

### Schritt 2: Designdokument bauen (LaTeX)
```bash
cd documents/designdoc-safety
make
```
* **Ergebnis:** `Campus26_Gruppe3_Designdokument.pdf`
* **Check:** Im Build-Log treten keine `Undefined control sequence`- oder `Emergency stop`-Fehler auf; Tabellen und Abbildungen erscheinen ohne abgeschnittene Ränder.

### Schritt 3: Designdokument Security bauen (LaTeX)
```bash
cd documents/designdoc-security
make
```
* **Ergebnis:** `Campus26_Gruppe3_Security.pdf`
* **Check:** Im Build-Log treten keine `Undefined control sequence`- oder `Emergency stop`-Fehler auf; Tabellen und Abbildungen erscheinen ohne abgeschnittene Ränder.

### Schritt 4: Quellcode-Referenz bauen und prüfen (Doxygen)
```bash
cd documents/software
doxygen Doxyfile.pi1
doxygen Doxyfile.pi2
```
* **Ergebnis:** `software/pi1_host/html/index.html` und `software/pi2_safety/html/index.html`
* **Check:** Doxygen meldet keine undokumentierten Parameter oder kaputten Querverweise (`WARN_IF_UNDOCUMENTED` / `WARN_NO_PARAMDOC`).

### Schritt 5: Statische Code- und MISRA-Prüfung (Cppcheck)
```bash
tools/check-misra.sh
tools/check-static.sh
```
* **Check:** Keine Befunde gegen die neun verpflichtenden MISRA-C:2012-Regeln (`Dir 2.1`, `3.1`, `4.1`, `4.6`, `4.7`, `4.10`, `4.11`, `Rule 14.2`, `Rule 15.1`).
