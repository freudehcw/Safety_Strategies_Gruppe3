# Pi 1 – Überblick (`pi1_host` & `common`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5), geprüft von: <Name>

## Aufgabe

Raspberry Pi 1 (`pi1_app`) bildet die nicht sicherheitsrelevante Bedien-, Anzeige- und Logging-Einheit (HMI). Er liest die gewünschte Geschwindigkeitsstufe über die Tastatur ein, sendet sie zyklisch an Pi 2, zeigt den empfangenen Systemzustand auf einem 20×4-I2C-LCD an und protokolliert Zustandswechsel, Fehlerereignisse und Messwerte in einer CSV-Datei[cite: 11, 12].

Fällt Pi 1 oder die Funkverbindung aus, schaltet Pi 2 den Motor selbstständig über den Kommunikations-Timeout (300 ms) ab[cite: 12, 16].

## Module

### Host-Anwendung (`src/pi1_host/`)

| Datei | Aufgabe | Bezug |
|---|---|---|
| `main_pi1.c` | Programmstart, Signalbehandlung (`SIGINT`/`SIGTERM`), Initialisierung der Subsysteme und geordnetes Herunterfahren | Abschnitt 2.1[cite: 12] |
| `options.c` / `.h` | Auswertung der Kommandozeilenparameter (`--bt-addr`, `--tcp`, `--key`, `--lcd-addr`, `--lcd-console`, `--log-dir`) | –[cite: 11, 12] |
| `shared.c` / `.h` | Thread-sichere Datensätze (`operator_cmd`, `link_status`, `app_ctrl`) mit je einem eigenen `pthread_mutex_t` | Abschnitt 2.7[cite: 12] |
| `input.c` / `.h` | Tastaturabfrage im nicht-kanonischen Terminalmodus (`termios` + `poll`) für `1`/`2`/`3` (Stufen) und `q` (Beenden) | Abschnitt 2.5[cite: 11, 12] |
| `bt_client.c` / `.h` | Kommunikations-Thread: Verbindungsaufbau (1 s Intervall), Session-Übernahme aus erstem `STATUS`, `HEARTBEAT` alle 100 ms, `STOP`/`ACK`-Handshake | SAF-05, SAF-09[cite: 12] |
| `ui_lcd.c` / `.h` | Anzeige-Thread: bereitet alle 100 ms die 4×20-Zeichen-Maske auf und blendet Werte bei > 300 ms Verbindungsausfall aus (`--`) | Abschnitt 2.6, 2.10[cite: 12] |
| `lcd_i2c.c` / `.h` | HD44780-LCD-Treiber über Linux-I2C (`/dev/i2c-1`, PCF8574-Expander, 4-Bit-Modus) | Abschnitt 2.10[cite: 11, 12] |
| `lcd_console.c` / `.h` | Konsolen-Backend für das LCD im Simulations- und Testbetrieb (`--lcd-console`) | Entwicklung[cite: 11, 12] |
| `logging.c` / `.h` | Logging-Thread: leert vier Thread-eigene Ringpuffer alle 100 ms in eine CSV-Datei (`./logs/pi1_*.csv`) | Festlegung 11[cite: 11, 12] |
| `pi1_config.h` | Takte, Timeouts, Puffergrößen und Standard-I2C-Adresse (`0x27`) | –[cite: 11, 12] |

### Gemeinsame Basis (`src/common/`)

| Datei | Aufgabe | Bezug |
|---|---|---|
| `crypto_utils.c` / `.h` | Laden des 256-Bit-PSK (`0600`-Prüfung), Löschen des Schlüssels nach Initialisierung, AES-256-GCM über OpenSSL EVP | SEC-01[cite: 11, 12] |
| `session.c` / `.h` | Verwaltung von Session-ID und streng monotonen Sequenznummern (Verbindungsabbau bei `UINT32_MAX`) | SEC-03, T2[cite: 12] |
| `protocol.c` / `.h` | Binäre Nachrichten serialisieren/deserialisieren (`HEARTBEAT`, `STATUS`, `STOP`, `ACK`) und Wertebereiche prüfen | SEC-02[cite: 12] |
| `proto_stream.c` / `.h` | Byte-Strom in Frames zerlegen, Typ und Rahmenlänge vor der Entschlüsselung prüfen | Abschnitt 5.2[cite: 12] |
| `transport.c` / `.h` | Einheitliche Socket-Schnittstelle für Bluetooth RFCOMM (Kanal 1) und TCP (`127.0.0.1`) | Abschnitt 2.8[cite: 11, 12] |
| `time_utils.c` / `.h` | Monotone Zeitbasis (`CLOCK_MONOTONIC`) für Perioden-Sleeps und Altersberechnungen | –[cite: 12] |
| `names.c` / `.h` | Klartextnamen für Zustände, Fehlercodes und Fahrstufen | –[cite: 13] |
| `config.h` / `types.h` | Systemweite Protokollkonstanten und MISRA-konforme Basistypen | –[cite: 12] |

## Threads und gemeinsame Daten

Jeder Datensatz hat genau einen schreibenden Thread und einen eigenen `pthread_mutex_t`. Unter dem Mutex wird ausschließlich kopiert; kein Thread hält zwei Mutexe gleichzeitig[cite: 12].

| Thread | Takt / Trigger | schreibt | liest |
|---|---|---|---|
| `main` | Ereignisgesteuert | `app_ctrl` (Programmende angefordert) | `link_status`[cite: 12] |
| `input` | `poll` auf `stdin` | `operator_cmd` (Sollstufe, `level_chosen`, `quit`) | –[cite: 12] |
| `comm` (`bt_client`) | 100 ms (`TIMER_ABSTIME`) / `poll` 50 ms | `link_status` (Verbindung, letzter `STATUS`, Zeitstempel) | `operator_cmd`, `app_ctrl`[cite: 12] |
| `display` (`ui_lcd`) | 100 ms | – (schreibt nur geänderte Zeilen auf I2C/Konsole) | `operator_cmd`, `link_status`[cite: 12] |
| `logging` | 100 ms (`fsync` jede Sekunde / sofort bei Ereignis) | – (schreibt CSV-Datei) | 4 Thread-Ringpuffer[cite: 12] |

## Ablauf von Start bis Ende

1. **Start & Prüfung:** `options_parse()` liest die Argumente, `crypto_load_key_file()` prüft Existenz, Größe (32 Byte) und Dateirechte (`0600`) des Schlüssels[cite: 11, 12]. Ohne gültigen Schlüssel startet Pi 1 nicht[cite: 11].
2. **Initialisierung:** Terminal wird auf nicht-kanonischen Modus umgestellt, LCD (I2C oder Konsole) und CSV-Logger werden geöffnet, danach starten die vier Worker-Threads (`input`, `comm`, `display`, `logging`)[cite: 11, 12].
3. **Warten auf Stufenwahl:** Nach dem Start ist keine Stufe aktiv (`level_chosen = false`). Pi 1 baut zwar die Verbindung zu Pi 2 auf und empfängt `STATUS`, sendet aber noch keine `HEARTBEAT`-Pakete[cite: 11].
4. **Betrieb:** Sobald der Bediener `1`, `2` oder `3` drückt, sendet `comm` alle 100 ms einen `HEARTBEAT`. `display` aktualisiert das LCD; bleibt `STATUS` länger als 300 ms aus, erscheint „Verbindung getrennt“ und alle Werte wechseln auf `--` (der Socket bleibt dabei offen, solange er nicht abbricht)[cite: 11, 12].
5. **Kontrolliertes Beenden (`q`, `SIGINT`, `SIGTERM`):**
   * `main` setzt `app_ctrl`[cite: 12].
   * Besteht eine aktive Session, sendet `comm` `STOP` und wartet höchstens 2 s auf `ACK` (ohne aktive Session wird „STOP nicht möglich“ protokolliert und sofort beendet)[cite: 11, 12].
   * Danach enden `comm`, `display` und zuletzt `logging` (damit alle gepufferten Ereignisse noch auf die SD-Karte geschrieben werden)[cite: 12].
   * `main` stellt die ursprünglichen Terminal-Einstellungen wieder her[cite: 12].

## Wichtige Designentscheidungen

* **Session-Übernahme mit dem ersten `STATUS`:** Pi 1 akzeptiert im Zustand `PHASE_WAIT_STATUS` die Session-ID und Sequenznummer des ersten gültigen `STATUS` (innerhalb von 1 s nach Verbindungsaufbau)[cite: 12]. Würde ein Angreifer dabei ein altes aufgezeichnetes Paket einspielen, verwirft Pi 2 alle folgenden Heartbeats wegen falscher Session-ID und wechselt in den sicheren Zustand `FEHLER`[cite: 12].
* **Thread-eigene Log-Ringpuffer:** Jeder Thread schreibt in seinen eigenen Ringpuffer (128 Einträge). Ist ein Puffer voll, werden zyklische 10-Hz-Messwerte verworfen; für Zustands- und Fehlerereignisse sind 32 Plätze fest reserviert[cite: 12].
* **Log-Spam-Schutz beim Verbindungsaufbau:** Schlägt `connect()` bei ausgeschaltetem Pi 2 im Sekundentakt fehl, wird nur der erste Fehlschlag einer Serie und jeder Wechsel von `errno` protokolliert.
* **Kryptografie nur im `comm`-Thread:** `EVP_CIPHER_CTX` wird einmal in `crypto_init()` angelegt und ausschließlich vom Kommunikations-Thread genutzt – dadurch sind keine zusätzlichen Mutexe nötig[cite: 12].
