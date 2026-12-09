# Safe Speed Monitoring (SSM) – Gruppe 3

Zwei-Rechner-Sicherheitsdemonstrator zur abstandsabhängigen Geschwindigkeitsbegrenzung und Notabschaltung eines Gleichstrommotors.

* **Raspberry Pi 1 (`pi1_host`):** Bedien-, Anzeige- und Logging-Einheit (Tastaturwahl der Sollstufe, 20×4 I2C-LCD, CSV-Logging) – *nicht sicherheitsrelevant*.
* **Raspberry Pi 2 (`pi2_safety`):** Echtzeit-Sicherheitssteuerung (`SCHED_FIFO`) mit zwei phasenversetzten HC-SR04-Ultraschallsensoren (Plausibilisierung P1–P4), TB6612FNG-Motoransteuerung und Hardware-Watchdog – *sicherheitsrelevant (fail-safe)*.
* **Kommunikation (`common`):** Authentifiziert und verschlüsselt über AES-256-GCM (OpenSSL) mit Session-ID und monotonen Sequenznummern via Bluetooth RFCOMM (Produktivbetrieb) oder TCP (Testbetrieb).

Detaillierte Informationen zur Softwarearchitektur, zum Zustandsautomaten und zum Soll-Ist-Abgleich finden sich unter [`documents/software/`](documents/software/README.md), offene Punkte in [`documents/software/offene_punkte.md`](documents/software/offene_punkte.md).

---

## Quickstart: Produktivbetrieb (Raspberry Pi 1 & 2)

### 1. Systemabhängigkeiten installieren (auf beiden Pis)
```bash
sudo ./tools/setup_pi.sh
```

### 2. Pre-Shared Key (256 Bit) erzeugen und verteilen
Auf einem der beiden Pis den Schlüssel generieren und anschließend sicher (z. B. via `scp`) auf das zweite Gerät kopieren:
```bash
sudo ./tools/gen_psk.sh
```
*(Standardpfad ist `/etc/ssm/psk.bin` mit Rechten `0600`. Niemals ins Git-Repository einchecken.)*

### 3. Kompilieren (jeweils auf Pi 1 und Pi 2)
```bash
mkdir -p build && cd build
cmake ..
make -j4
```

### 4. Bluetooth koppeln
Pi 1 und Pi 2 einmalig mit `bluetoothctl` koppeln und dabei den Zahlencode auf **beiden** Pis bestätigen. Die Programme verlangen die Sicherheitsstufe `BT_SECURITY_HIGH` und bauen ohne eine solche Kopplung keine Verbindung auf. Anleitung: [`documents/software/pi1_inbetriebnahme.md`](documents/software/pi1_inbetriebnahme.md), Schritt 6.

### 5. Starten
* **Raspberry Pi 2 (Safety Controller, benötigt `root` für GPIO, `SCHED_FIFO`, `mlockall` & Watchdog):**
  ```bash
  sudo ./build/pi2_app --peer <BLUETOOTH-MAC-PI1> --key /etc/ssm/psk.bin
  ```
  `--peer` lässt nur Pi 1 als Gegenstelle zu. Ohne die Option startet Pi 2 mit einer Warnung und nimmt jede gekoppelte Gegenstelle an.
* **Raspberry Pi 1 (Host / HMI):**
  ```bash
  ./build/pi1_app --bt-addr <BLUETOOTH-MAC-PI2> --key /etc/ssm/psk.bin
  ```

---

## Quickstart: Lokale Simulation & Dokumentation (Dev-PC / Linux)

Für Entwicklung, Tests ohne Raspberry-Pi-Hardware (Simulations-HAL + TCP) sowie den Build der LaTeX-Dokumentation:

### 1. Entwicklungs- und Doku-Pakete installieren (Fedora / openSUSE / Debian)
```bash
./tools/setup_docs.sh
```

### 2. Simulation & Test-Binary bauen und starten
```bash
mkdir -p build && cd build
cmake ..
make -j4

# Temporären Test-Schlüssel erzeugen
../tools/gen_psk.sh ./test_psk.bin

# Terminal 1: Pi 2 im Simulations- und Testmodus starten
./pi2_app_test --tcp 5555 --key ./test_psk.bin

# Terminal 2: Pi 1 mit Konsolen-LCD verbinden
./pi1_app --tcp --tcp-host 127.0.0.1 --tcp-port 5555 --lcd-console --key ./test_psk.bin
```

### 3. Tests
```bash
cd build
ctest --output-on-failure        # Unit-Tests und Integrationstests (ca. 20 s)
ctest -L e2e --output-on-failure # nur die Integrationstests
```
Die Integrationstests (`tests/e2e/run_e2e.py`) starten die echten Programme über TCP gegeneinander und prüfen Test-Log, Ausgaben und Exit-Codes. Sie brauchen das Python-Paket `cryptography` (sonst werden sie übersprungen) und laufen nur mit simulierter Hardware. Ohne Echtzeit-Priorität ist eine Reaktionszeit über 350 ms nur eine Warnung; `--strict-timing` macht daraus einen Fehler.

| Testfall | Unit-Test (`tests/`) | Integrationstest (`tests/e2e/run_e2e.py`) |
|---|---|---|
| TC-01 Sensor ungültig | `test_pi2`: `test_p1_range`, `test_invalid_sensor` | `test_tc01_kein_echo` |
| TC-01a Messbereich (P1) | `test_pi2`: `test_p1_range` | `test_tc01a_messbereich` |
| TC-01b Sprung (P2) | `test_pi2`: `test_p2_rate` | `test_tc01b_sprung` |
| TC-02 Quervergleich (P3) | `test_pi2`: `test_cross_check`, `test_cross_check_single_update` | `test_tc02_quervergleich` |
| TC-03 Verbindungsverlust | `test_pi2`: `test_comm_timeout` | `test_tc03_heartbeat_aus`, `test_tc03_tc07_pi1_abbruch` (mit Reaktionszeit) |
| TC-04 Datenalter (P4) | `test_pi2`: `test_stale_data` | `test_tc04_datenalter` |
| TC-05 Objekt im Sicherheitsabstand | `test_pi2`: `test_object_stop` | `test_tc05_objekt` |
| TC-06 Programmende | `test_pi2`: `test_shutdown` | `test_tc06_stop_ack`, `test_sigterm` |
| TC-07 Wiederanlauf | `test_pi2`: `test_comm_timeout`, `test_object_stop` | in `test_tc01_kein_echo`, `test_tc03_*`, `test_tc05_objekt` |
| TC-08 Spoofing | `test_pi2`: `test_protocol`; `test_common` | `test_tc08_spoofing`, `test_pi1_verwirft`, `test_falscher_schluessel` |
| TC-09 Replay | `test_common` (Session) | `test_tc09_replay`, `test_pi1_verwirft` |
| Formatfehler, stille Verbindung | – | `test_formatfehler`, `test_stille_verbindung` |

Nicht abgedeckt sind echte Sensoren, Motor, Hardware-Watchdog und Bluetooth; diese Punkte werden am Aufbau geprüft (siehe offene Punkte).

### 4. LaTeX-Designdokument bauen
```bash
cd documents/designdoc-safety
make
```

---

## Einsatz von Sprachmodellen

Teile des Codes und der Dokumentation wurden mit Unterstützung von Sprachmodellen erstellt. Werkzeug und Modell stehen im Kopfkommentar jeder betroffenen Datei, zusammen mit dem Vermerk `geprueft von: <Name>` für die Durchsicht durch ein Gruppenmitglied.

| Teil | Werkzeug und Modell | Prüfung |
|---|---|---|
| `src/pi2_safety/`, `tests/test_pi2.c`, `tests/e2e/`, `tools/pi1_sim.py`, `src/common/app_signals.*` | Claude Code mit Claude Fable 5.2 und Claude Opus 5.5 | Build mit `-Werror`, Unit- und Integrationstests (`ctest`), cppcheck mit MISRA-Addon, Betrieb am Aufbau |
| `src/pi1_host/`, übrige Dateien in `src/common/`, `tools/mock_pi2/` | Claude Code mit Claude Opus 5.5 | Build mit `-Werror`, Unit-Tests, cppcheck mit MISRA-Addon, Betrieb am Aufbau |
| Dokumentation unter `documents/software/` | Claude Code (siehe Kopf der jeweiligen Datei) | Durchsicht durch die Gruppe |

Die Durchsicht durch ein zweites Gruppenmitglied ist noch offen (Platzhalter `<Name>`).
