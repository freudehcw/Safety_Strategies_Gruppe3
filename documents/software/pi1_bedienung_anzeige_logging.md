# Pi 1 – Bedienung, Anzeige und Logging (`input.c`, `ui_lcd.c`, `lcd_i2c.c`, `logging.c`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5), geprüft von: <Name>

Keine dieser Funktionen ist sicherheitsrelevant: Fällt eine davon aus, bleibt die Abschaltung durch Pi 2 unverändert wirksam.

## Teil A: Bedienung (`input.c`)

**Aufgabe:** Der Thread `input` liest Tasten im nicht-kanonischen Terminalmodus (`termios`, ohne Enter, ohne Echo) mit `poll()` und 50 ms Timeout. `1`/`2`/`3` wählen LOW/MEDIUM/HIGH, `q` beendet das Programm. Das Ergebnis steht in `operator_cmd` (eigener Mutex).

**Wichtige Entscheidungen:**
* **Keine Standardstufe:** Bis zur ersten Taste bleibt `level_chosen = false`; Pi 1 sendet keine Heartbeats, Pi 2 lässt den Motor aus.
* Die ursprünglichen Terminal-Einstellungen werden beim Ende wiederhergestellt, auch im Signal-Handler (`tcsetattr` ist async-signal-sicher).

## Teil B: Anzeige (`ui_lcd.c`, `lcd_i2c.c`, `lcd_console.c`)

**Aufgabe:** Der Thread `display` baut alle 100 ms die 20×4-Maske aus `operator_cmd` und `link_status`:

| Zeile | Inhalt |
|---|---|
| 1 | `Status: <Zustand von Pi 2>` |
| 2 | `Soll:<gewählt> Ist:<aktiv>` bzw. `Stufe waehlen 1/2/3` |
| 3 | `d_min: <Abstand> cm` |
| 4 | `kein Fehler` / `Fehler:<Code>` / `Verbindung getrennt` / Ergebnis des Beendens |

**Treiber `lcd_i2c.c`:** HD44780 über PCF8574-I2C-Expander (`/dev/i2c-1`, Adresse `0x27`). Initialisierung im 4-Bit-Modus nach Datenblatt, jedes Byte als zwei Halbbytes mit Enable-Puls. Je Zeile ein einziger `write()`, nur druckbares ASCII. `lcd_console.c` ersetzt das LCD in Simulation und Tests (`--lcd-console`).

**Wichtige Entscheidungen:**
* **Veraltete Werte nicht als aktuell zeigen (Abschnitt 2.6):** Kam länger als 300 ms kein gültiger `STATUS`, zeigen Zustand, Ist-Stufe und `d_min` `--`.
* **Nur geänderte Zeilen schreiben:** Eine Zeile über I2C dauert rund 12 ms; vier Zeilen in jedem Zyklus würden den 100-ms-Takt unnötig belasten.
* **LCD-Ausfall hält das Programm nicht an (Abschnitt 2.10):** Fehler werden einmal als `LCD_AUSFALL` protokolliert, danach läuft Pi 1 ohne LCD weiter.

## Teil C: Logging (`logging.c`)

**Aufgabe:** Jeder Thread schreibt Ereignisse und Messwerte in einen **eigenen** Ringpuffer (128 Einträge, davon 32 nur für Ereignisse). Der Thread `logging` leert alle 100 ms alle Puffer und schreibt sie nach Zeit sortiert in `./logs/pi1_<Datum>_<Zeit>.csv` mit den Spalten `wall_time, mono_ms, type, event, state, error, level_requested, level_active, d1_mm, d2_mm`.

**Wichtige Entscheidungen (Festlegung 11):**
* **Kein Datei-Zugriff in den Arbeitsthreads:** Eine langsame SD-Karte kann `comm` oder `display` nicht verzögern; unter dem Mutex wird nur kopiert.
* **Ereignisse haben Vorrang:** Ist ein Puffer voll, werden zuerst zyklische Messwerte verworfen. Die Anzahl verworfener Einträge wird selbst protokolliert.
* **Auf die Karte schreiben:** `fflush` + `fsync` einmal pro Sekunde, bei dringenden Ereignissen (z. B. Verbindungsverlust, Fehler) sofort.
* **Zeitlich sortiert:** Jeder Puffer ist in sich sortiert; beim Leeren wird immer der früheste nächste Eintrag aller Puffer geschrieben.

## Leicht übersehene Stellen

* Nach einem harten Abbruch (z. B. `kill -9`) bleibt das Terminal im nicht-kanonischen Modus; `reset` stellt es wieder her.
* Die HD44780-Zeilenadressen sind nicht fortlaufend (`0x00`, `0x40`, `0x14`, `0x54`).
* Die Log-Puffer sind statisch angelegt (kein `malloc` im Betrieb); der Sammelpuffer im Logging-Thread ist `static`, weil er für den Thread-Stack zu groß wäre.

## Mögliche Prüfungsfragen

1. **Warum gibt es nach dem Start keine voreingestellte Geschwindigkeitsstufe?**
   Damit der Motor nie ohne bewusste Entscheidung des Bedieners anläuft. Bis eine Taste `1`–`3` gedrückt wird, sendet Pi 1 keine Heartbeats; Pi 2 erhält keine gültige Stufe und lässt den Motor aus.

2. **Warum zeigt das LCD nach 300 ms ohne `STATUS` `--` statt der letzten Werte?**
   Die letzten Werte könnten nicht mehr stimmen, z. B. hat Pi 2 den Motor inzwischen abgeschaltet. Ein veralteter Wert, der als aktuell erscheint, würde den Bediener täuschen. Die 300 ms entsprechen dem Kommunikations-Timeout von Pi 2.

3. **Warum schreiben die Threads nicht direkt in die CSV-Datei?**
   Schreiben auf die SD-Karte kann einige zehn Millisekunden blockieren. Der Kommunikations-Thread muss aber alle 100 ms einen Heartbeat senden. Deshalb kopieren die Threads nur in ihren Ringpuffer; das langsame Schreiben macht allein der Logging-Thread.

4. **Was passiert, wenn ein Log-Ringpuffer voll ist?**
   Neue Messwerte werden verworfen, die 32 reservierten Plätze bleiben für Zustands- und Fehlerereignisse frei. Die Zahl der verworfenen Einträge wird gezählt und als eigener Eintrag protokolliert. So geht kein Ereignis unbemerkt verloren.

5. **Ist der Ausfall des LCD ein Sicherheitsproblem?**
   Nein. LCD und Logging sind keine Safety-Funktionen, die Abschaltung erfolgt ausschließlich auf Pi 2. Pi 1 protokolliert den Ausfall einmal als `LCD_AUSFALL` und arbeitet ohne Anzeige weiter; Heartbeats und Beenden bleiben möglich.
