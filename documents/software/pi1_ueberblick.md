# Pi 1 – Überblick (`pi1_host` & `common`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5), geprüft von: <Name>

## Aufgabe

Raspberry Pi 1 (`pi1_app`) bildet die nicht sicherheitsrelevante Bedien-, Anzeige- und Logging-Einheit (HMI). Er liest die gewünschte Geschwindigkeitsstufe über die Tastatur ein, sendet sie zyklisch an Pi 2, zeigt den empfangenen Systemzustand auf einem 20×4-I2C-LCD an und protokolliert Zustandswechsel, Fehlerereignisse und Messwerte in einer CSV-Datei.

Fällt Pi 1 oder die Funkverbindung aus, schaltet Pi 2 den Motor selbstständig über den Kommunikations-Timeout (300 ms) ab.

## Module

### Host-Anwendung (`src/pi1_host/`)

| Datei | Aufgabe | Bezug |
|---|---|---|
| `main_pi1.c` | Programmstart, Signalbehandlung (`SIGINT`/`SIGTERM`), Initialisierung der Subsysteme und geordnetes Herunterfahren | Abschnitt 2.1 |
| `options.c` / `.h` | Auswertung der Kommandozeilenparameter (`--bt-addr`, `--tcp`, `--key`, `--lcd-addr`, `--lcd-console`, `--log-dir`) | – |
| `shared.c` / `.h` | Thread-sichere Datensätze (`operator_cmd`, `link_status`, `app_ctrl`) mit je einem eigenen `pthread_mutex_t` | Abschnitt 2.7 |
| `input.c` / `.h` | Tastaturabfrage im nicht-kanonischen Terminalmodus (`termios` + `poll`) für `1`/`2`/`3` (Stufen) und `q` (Beenden) | Abschnitt 2.5 |
| `bt_client.c` / `.h` | Kommunikations-Thread: Verbindungsaufbau (1 s Intervall), Session-Übernahme aus erstem `STATUS`, `HEARTBEAT` alle 100 ms, `STOP`/`ACK`-Handshake | SAF-05, SAF-09 |
| `ui_lcd.c` / `.h` | Anzeige-Thread: bereitet alle 100 ms die 4×20-Zeichen-Maske auf und blendet Werte bei > 300 ms Verbindungsausfall aus (`--`) | Abschnitt 2.6, 2.10 |
| `lcd_i2c.c` / `.h` | HD44780-LCD-Treiber über Linux-I2C (`/dev/i2c-1`, PCF8574-Expander, 4-Bit-Modus) | Abschnitt 2.10 |
| `lcd_console.c` / `.h` | Konsolen-Backend für das LCD im Simulations- und Testbetrieb (`--lcd-console`) | Entwicklung |
| `logging.c` / `.h` | Logging-Thread: leert vier Thread-eigene Ringpuffer alle 100 ms in eine CSV-Datei (`./logs/pi1_*.csv`) | Festlegung 11 |
| `pi1_config.h` | Takte, Timeouts, Puffergrößen und Standard-I2C-Adresse (`0x27`) | – |

### Gemeinsame Basis (`src/common/`)

| Datei | Aufgabe | Bezug |
|---|---|---|
| `crypto_utils.c` / `.h` | Laden des 256-Bit-PSK (`0600`-Prüfung), Löschen des Schlüssels nach Initialisierung, AES-256-GCM über OpenSSL EVP | SEC-01 |
| `session.c` / `.h` | Verwaltung von Session-ID und streng monotonen Sequenznummern (Verbindungsabbau bei `UINT32_MAX`) | SEC-03, T2 |
| `protocol.c` / `.h` | Binäre Nachrichten serialisieren/deserialisieren (`HEARTBEAT`, `STATUS`, `STOP`, `ACK`) und Wertebereiche prüfen | SEC-02 |
| `proto_stream.c` / `.h` | Byte-Strom in Frames zerlegen, Typ und Rahmenlänge vor der Entschlüsselung prüfen | Abschnitt 5.2 |
| `transport.c` / `.h` | Einheitliche Socket-Schnittstelle für Bluetooth RFCOMM (Kanal 1) und TCP (`127.0.0.1`) | Abschnitt 2.8 |
| `time_utils.c` / `.h` | Monotone Zeitbasis (`CLOCK_MONOTONIC`) für Perioden-Sleeps und Altersberechnungen | – |
| `names.c` / `.h` | Klartextnamen für Zustände, Fehlercodes und Fahrstufen | – |
| `config.h` / `types.h` | Systemweite Protokollkonstanten und MISRA-konforme Basistypen | – |

## Threads und gemeinsame Daten

Jeder Datensatz hat genau einen schreibenden Thread und einen eigenen `pthread_mutex_t`. Unter dem Mutex wird ausschließlich kopiert; kein Thread hält zwei Mutexe gleichzeitig.

| Thread | Takt / Trigger | schreibt | liest |
|---|---|---|---|
| `main` | Ereignisgesteuert | `app_ctrl` (Programmende angefordert) | `link_status` |
| `input` | `poll` auf `stdin` | `operator_cmd` (Sollstufe, `level_chosen`, `quit`) | – |
| `comm` (`bt_client`) | 100 ms (`TIMER_ABSTIME`) / `poll` 50 ms | `link_status` (Verbindung, letzter `STATUS`, Zeitstempel) | `operator_cmd`, `app_ctrl` |
| `display` (`ui_lcd`) | 100 ms | – (schreibt nur geänderte Zeilen auf I2C/Konsole) | `operator_cmd`, `link_status` |
| `logging` | 100 ms (`fsync` jede Sekunde / sofort bei Ereignis) | – (schreibt CSV-Datei) | 4 Thread-Ringpuffer |

## Ablauf von Start bis Ende

1. **Start & Prüfung:** `options_parse()` liest die Argumente, `crypto_load_key_file()` prüft Existenz, Größe (32 Byte) und Dateirechte (`0600`) des Schlüssels. Ohne gültigen Schlüssel startet Pi 1 nicht.
2. **Initialisierung:** Das Terminal wird auf den nicht-kanonischen Modus umgestellt, LCD (I2C oder Konsole) und CSV-Logger werden geöffnet, danach starten die vier Worker-Threads (`input`, `comm`, `display`, `logging`).
3. **Warten auf Stufenwahl:** Nach dem Start ist keine Stufe aktiv (`level_chosen = false`). Pi 1 baut die Verbindung zu Pi 2 auf und empfängt `STATUS`, sendet aber noch keine `HEARTBEAT`-Pakete.
4. **Betrieb:** Sobald der Bediener `1`, `2` oder `3` drückt, sendet `comm` alle 100 ms einen `HEARTBEAT`. `display` aktualisiert das LCD; bleibt `STATUS` länger als 300 ms aus, erscheint „Verbindung getrennt“ und alle Werte wechseln auf `--` (der Socket bleibt offen, solange er nicht abbricht).
5. **Kontrolliertes Beenden (`q`, `SIGINT`, `SIGTERM`):**
   * `main` setzt `app_ctrl`.
   * Besteht eine aktive Session, sendet `comm` `STOP` und wartet höchstens 2 s auf `ACK` (ohne aktive Session wird „STOP nicht möglich“ protokolliert und sofort beendet).
   * Danach enden `comm`, `display` und zuletzt `logging` (alle gepufferten Ereignisse werden noch auf die SD-Karte geschrieben).
   * `main` stellt die ursprünglichen Terminal-Einstellungen wieder her.

## Wichtige Designentscheidungen

* **Session-Übernahme mit dem ersten `STATUS`:** Pi 1 akzeptiert im Zustand `PHASE_WAIT_STATUS` die Session-ID und Sequenznummer des ersten gültigen `STATUS` (innerhalb von 1 s nach Verbindungsaufbau). Spielt ein Angreifer dabei ein altes aufgezeichnetes Paket ein, verwirft Pi 2 alle folgenden Heartbeats wegen falscher Session-ID und wechselt in den sicheren Zustand `FEHLER`.
* **Thread-eigene Log-Ringpuffer:** Jeder Thread schreibt in seinen eigenen Ringpuffer (128 Einträge). Ist ein Puffer voll, werden zyklische 10-Hz-Messwerte verworfen; für Zustands- und Fehlerereignisse sind 32 Plätze fest reserviert. Der Logging-Thread kopiert bei jedem Durchgang alle Puffer und schreibt die Einträge nach `mono_ms` sortiert, sodass Datei und Konsole zeitlich geordnet sind.
* **Log-Spam-Schutz beim Verbindungsaufbau:** Schlägt `connect()` bei ausgeschaltetem Pi 2 im Sekundentakt fehl, wird nur der erste Fehlschlag einer Serie und jeder Wechsel von `errno` protokolliert.
* **Wartezeit nach Verbindungsverlust:** Der nächste Verbindungsversuch folgt eine Sekunde nach dem Verlust, nicht sofort. Sonst verbindet sich Pi 1 während des Beendens von Pi 2 noch einmal und meldet den Verlust doppelt.
* **Hinweis bei falschem Schlüssel:** Scheitern in einer neuen Verbindung alle Nachrichten von Pi 2 an der Tag-Prüfung, trennt Pi 1 mit dem Grund `Schluessel falsch?` und gibt einmalig einen Hinweis auf der Konsole aus.
* **Bluetooth-Sicherheitsstufe:** Der RFCOMM-Socket verlangt `BT_SECURITY_HIGH` (in `common/transport.c`); die Pis müssen mit Bestätigung des Zahlencodes gekoppelt sein (siehe [pi1_inbetriebnahme.md](pi1_inbetriebnahme.md), Schritt 6).
* **Kryptografie nur im `comm`-Thread:** `EVP_CIPHER_CTX` wird einmal in `crypto_init()` angelegt und ausschließlich vom Kommunikations-Thread genutzt – dadurch sind keine zusätzlichen Mutexe erforderlich.

## MISRA-C:2012-Konformitätsnachweis

Geprüft gegen die neun verpflichtenden Regeln gemäß Projektfestlegung (`documents/vorgaben/MISRA_C_verpflichtende_Regeln.pdf`), wie bei Pi 2 (siehe [pi2_ueberblick.md](pi2_ueberblick.md), Abschnitt 5). **Geltungsbereich:** `src/pi1_host/`, `src/common/` und `tools/mock_pi2/`. Automatisiert prüft das `cppcheck`-MISRA-Addon (`tools/check-misra.sh`) davon nur Rule 14.2 und Rule 15.1; die Directives sind durch Build, Tests und Review belegt.

| Regel | Inhalt | Status | Nachweis |
|---|---|---|---|
| **Dir 2.1** | Übersetzung ohne Fehler | erfüllt | GCC mit `-std=c11 -Wall -Wextra -Wpedantic -Wshadow -Werror` (CMake) ohne Fehler/Warnungen auf Pi 1 und in der PC-Simulation. |
| **Dir 3.1** | Rückverfolgbarkeit zu Anforderungen | erfüllt | Kommentare verweisen auf SAF, SEC, Abschnitte und Festlegungen des Designdokuments; Erweiterungen stehen in [abweichungen.md](abweichungen.md). |
| **Dir 4.1** | Laufzeitfehler minimieren | erfüllt | Zeiger-, Längen- und Bereichsprüfungen vor jedem Zugriff, Frame-Länge vor der Entschlüsselung geprüft, keine dynamische Speicherverwaltung im zyklischen Betrieb; Unit-Tests `test_common`, `test_pi1` und Integrationstests `tests/e2e/run_e2e.py`. |
| **Dir 4.6** | Typen mit fester Breite | erfüllt (mit Ausnahmen) | Durchgehend `<stdint.h>`-Typen, `bool`, `size_t`, `char_t` (Ausnahmen siehe unten). |
| **Dir 4.7** | Fehlerinformationen auswerten | erfüllt (Projektliste) | Eigene `int32_t`-Rückgaben, POSIX-, BlueZ- und OpenSSL-Fehlercodes werden ausgewertet (Ausnahmen siehe unten). |
| **Dir 4.10** | Include-Guards | erfüllt | `#ifndef NAME_H` / `#define NAME_H` in allen Headern. |
| **Dir 4.11** | Bibliotheksargumente prüfen | erfüllt | Längenprüfungen vor `memcpy`/`memmove`, `strtoll` mit `errno`- und Endzeigerprüfung, Bluetooth-Adresse vor `str2ba` geprüft, RFCOMM-Kanal `1..30`, Puffergrößen bei `snprintf`/`strerror_r`. |
| **Rule 14.2** | Wohlgeformte `for`-Schleifen | erfüllt | Zweiter Ausdruck enthält nur Schleifenzähler und bool-Flags; die Schleife in `ui_lcd.c` (`output_lines`) nutzt dafür das Flag `ok` statt `result == 0`. |
| **Rule 15.1** | Kein `goto` | erfüllt | Kein `goto` im Code. |

### Dokumentierte Abweichungen (Deviations)
* **Dir 4.1 (Kryptografie-Bibliothek):** wie bei Pi 2 – `crypto_init()` legt beim Start einmalig zwei `EVP_CIPHER_CTX` über OpenSSL an; im zyklischen Betrieb wird kein Speicher angefordert.
* **Dir 4.6 (Standard-Basistypen), nur wo eine fremde Schnittstelle sie vorgibt:**
  * OpenSSL EVP: `int outl` und `(int)`-Casts für Längen in `crypto_utils.c` (Längen sind vorher auf ≤ Frame-Größe begrenzt).
  * Socket-API: `int so_error` (`getsockopt`) und `int one` (`setsockopt`) in `transport.c`.
  * `ioctl(..., I2C_SLAVE, (unsigned long)addr)` in `lcd_i2c.c`, `strerror_r((int)err, ...)` in `bt_client.c`.
  * `<signal.h>`: Handler `void f(int signum)` in `main_pi1.c` und `app_signals.h`; `main(int argc, char **argv)`.
  * `strtoll`: Ergebnis als `long long` in `options.c`, danach auf den Zielbereich geprüft.
  * `setvbuf`: Puffer `static char g_stdio_buf[]` in `logging.c`.
  * `printf`-Familie: Casts auf `unsigned`, `long`, `unsigned long long` passend zum Formatbezeichner (`%u`, `%ld`, `%llu`) in `logging.c`, `options.c`, `ui_lcd.c`.
  * Testwerkzeug `tools/mock_pi2` (läuft nur auf dem Entwicklungsrechner): `unsigned` für `sscanf("%u")`, `long` aus `strtol`, `(int)` für `fgets`, `double` für die Zeitausgabe.
* **Dir 4.7 (bewusst ignorierte Rückgabewerte):** `printf`/`fprintf`/`snprintf`/`fflush`/`strftime` (Anzeige- und Diagnoseausgaben, Puffer vorher ausreichend groß), `close`/`fclose`/`pthread_mutex_destroy` im Aufräumpfad, `pthread_mutex_unlock` (nach erfolgreichem Lock desselben Threads), `tcsetattr` beim Wiederherstellen des Terminals (Ende bzw. Signal-Handler), `poll(NULL, 0, …)` als reine Wartezeit, `signal`/`raise` in `on_fatal`, `log_ring_push` (Verwerfen wird im Ringpuffer gezählt und protokolliert) sowie `memset`/`memcpy`/`memmove` (liefern den Zielzeiger).
