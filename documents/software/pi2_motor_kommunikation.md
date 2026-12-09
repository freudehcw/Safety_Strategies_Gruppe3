# Pi 2 – Motorsteuerung, HAL und Kommunikation (`motor.c`, `hal_*.c`, `bt_server.c`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Fable 5.2 und Claude Opus 5.5), geprüft von: <Name>

---

## Teil A: Motorsteuerung, Hardware-Schicht und Watchdog (`motor.c`, `hal_*.c`, `watchdog.c`)

### 1. Ablauf der Motorsteuerung
Der Motorsteuerungs-Thread setzt ausschließlich die Fahrstufe um, die `safety_logic` in `safety_state` freigegeben hat; alles andere führt zu Motor AUS (SAF-01):

1. Wartet an der Condition-Variable von `safety_state` (höchstens 50 ms).
2. Prüft zwei Bedingungen: Zustand ist `BETRIEB` **und** `safety_state` wurde vor höchstens 150 ms (`SAFETY_ALIVE_TIMEOUT_MS`) aktualisiert.
3. Bestimmt das Tastverhältnis über `motor_duty_permille()` (vorläufig: `LOW = 40 %`, `MEDIUM = 65 %`, `HIGH = 90 %`, sonst `0 %`).
4. Bei `0 %` wird `hal_motor_off()` in **jedem** Durchlauf erneut aufgerufen; bei aktiver Stufe wird `hal_motor_run()` bei Stufenwechsel gesetzt.
5. Meldet die tatsächlich umgesetzte Stufe und die `generation` in `motor_status` zurück. Schlägt das Abschalten fehl, wird der Zustand als „unbekannt“ gemeldet (wodurch der Watchdog nicht mehr bedient wird). Hat sie den Motor im Zustand `SHUTDOWN` abgeschaltet, setzt sie zusätzlich `off_in_shutdown`; erst dann darf die Kommunikation das `ACK` senden.

### 2. Schaltreihenfolge am Motortreiber TB6612FNG
`STBY` (Enable) wird beim Abschalten zuerst und beim Einschalten zuletzt geschaltet, damit der Treiber nie in einem undefinierten Zwischenzustand aktiv ist:

| Vorgang | Reihenfolge |
|---|---|
| **Abschalten** | `STBY = LOW` $\rightarrow$ `PWM = 0` $\rightarrow$ `AIN1 = LOW, AIN2 = LOW` |
| **Einschalten** | `AIN1 = HIGH, AIN2 = LOW` $\rightarrow$ `PWM` setzen $\rightarrow$ `STBY = HIGH` |

### 3. Hardware-Abstraktion (`hal.h`) und Watchdog (`watchdog.c`)
* **`hal_pigpio.c` (Raspberry Pi):** Erzeugt 20-kHz-Hardware-PWM auf GPIO 18 (`gpioHardwarePWM`) und erfasst HC-SR04-Echos über Flanken-Callbacks. Eigene `pigpio`-Signalhandler sind via `PI_CFG_NOSIGHANDLER` deaktiviert, damit `SIGINT`/`SIGTERM` geordnet ablaufen.
* **`hal_sim.c` (PC-Simulation):** Wird automatisch gewählt, wenn `pigpio` nicht vorhanden ist, und gibt Motorbefehle auf der Konsole aus.
* **`hal_motor_emergency_off()`:** Setzt im Fatal-Signal-Handler (`SIGSEGV`/`SIGABRT`) direkt `STBY = LOW`.
* **Hardware-Watchdog (`watchdog.c`):** Nutzt `/dev/watchdog` (`bcm2835_wdt`, 1 s Timeout, erfordert `dtparam=watchdog=on` und deaktiviertes `RuntimeWatchdogSec` in systemd). Wird vor Thread-Start geöffnet, im Betrieb zyklisch von `safety_logic` bedient und beim regulären Beenden per `'V'` (*Magic Close*) geschlossen. In der Simulation wird er nicht geöffnet.

---

## Teil B: Kommunikationsserver (`bt_server.c`)

### 1. Aufgabe und `common/`-Anbindung
`bt_server_thread` nimmt genau eine Verbindung von Pi 1 an, validiert eingehende Nachrichten, aktualisiert `comm_data` und sendet alle 100 ms den System-`STATUS` (SAF-05). Die Protokoll- und Kryptografieregeln stammen aus `src/common/`:
* `transport`: RFCOMM Kanal 1 (Betrieb) oder TCP auf `127.0.0.1` (`--tcp PORT` für Tests). RFCOMM-Sockets verlangen `BT_SECURITY_HIGH`: Nur ein mit Bestätigung des Zahlencodes gekoppeltes Gerät kann sich verbinden, und die Funkstrecke ist zusätzlich auf Bluetooth-Ebene verschlüsselt.
* `session`: Zufällige 32-Bit-Session-ID pro Verbindung, Replay-Prüfung und überlauffreie Sendezähler.
* `proto_stream`: Zerlegt den Byte-Strom in Frames und baut bei unbekanntem Typ oder falscher Länge die Verbindung ab.
* `protocol` & `crypto_utils`: Big-Endian-Serialisierung und AES-256-GCM (OpenSSL EVP).

### 2. Frame-Aufbau (Big-Endian)

| Offset | Feld | Größe | Hinweise |
|---|---|---|---|
| 0 | Typ | 1 Byte | `HEARTBEAT`, `STATUS`, `STOP`, `ACK` |
| 1 | Länge $n$ | 2 Byte | Nutzdatenlänge |
| 3 | Session-ID | 4 Byte | Teil der AAD (Bytes 0–10) |
| 7 | Sequenznummer | 4 Byte | Teil der AAD (Bytes 0–10) |
| 11 | Nonce | 12 Byte | Eindeutig pro Paket |
| 23 | Nutzdaten | $n$ Byte | AES-256-GCM-verschlüsselt |
| $23 + n$ | GCM-Tag | 16 Byte | Authentizität & Integrität |

### 3. Verbindungsablauf, Prüfungsreihenfolge und Shutdown/ACK

1. **Verbindungsaufbau:** `transport_accept()` wartet max. 50 ms. Ist mit `--peer` die Bluetooth-Adresse von Pi 1 angegeben, vergleicht `transport_peer_is()` sie mit der Adresse der Gegenstelle laut Kernel; jede andere Gegenstelle wird sofort getrennt. Danach erzeugt `session_start_server()` eine neue Session-ID und sendet sofort einen initialen `STATUS`. Im Zustand `SHUTDOWN` werden keine neuen Verbindungen mehr angenommen.
2. **Strenge Prüfungsreihenfolge beim Empfang:**
   * **Tag (`proto_decode`)** $\rightarrow$ **Session-ID & Sequenznummer (`session_check_rx`)** $\rightarrow$ **Wertebereich**.
   * Schlagen Tag, Session-ID oder Sequenznummer fehl, wird die Nachricht verworfen (stammt nicht nachweislich von Pi 1).
   * Sind Tag, Session-ID und Sequenznummer gültig, aber Inhalt/Typ unzulässig, wird die Sequenznummer übernommen (Replay-Schutz) und `comm_data` sofort invalidiert $\rightarrow$ `FEHLER / KOMMUNIKATION` im nächsten 50-ms-Zyklus (Abschnitt 2.6).
3. **Zeitgrenzen der Verbindung:** Bleibt ein angefangener Frame länger als 200 ms unvollständig, wird die Verbindung abgebaut (zurückgehaltene Restbytes). Ohne `--peer` wird sie außerdem abgebaut, wenn 5 s lang keine echte Nachricht kommt (Schlüssel und Session stimmen), damit ein schweigendes Gerät den einzigen Verbindungsplatz nicht dauerhaft belegt. Mit `--peer` entfällt diese Grenze, weil die Gegenstelle als Pi 1 bestätigt ist; Pi 1 sendet vor der Stufenwahl absichtlich nichts.
4. **Zyklischer `STATUS` (alle 100 ms):** Überträgt Zustand, Fehlercode, aktive Stufe sowie $d_1$ und $d_2$ (`0xFFFF` bei ungültigem Messwert). Sendefehler bauen die Verbindung ab.
5. **Kein Sequenzüberlauf:** Erreicht der Sendezähler $2^{32} - 1$, beendet Pi 2 die Verbindung geordnet und startet eine neue Session (T2, Abschnitt 5.2).
6. **Zweistufiges Shutdown & ACK:** Wechselt Pi 2 in `SHUTDOWN`, wartet `bt_server` bis zu 500 ms auf `off_in_shutdown` aus `motor_status`, sendet einen letzten `STATUS` (`STATE_SHUTDOWN`) und danach – ausschließlich bei einem vorherigen `STOP` von Pi 1 – das `ACK` (SAF-09).
7. **Kryptografie-Isolation:** `main_pi2.c` lädt `/etc/ssm/psk.bin` einmalig beim Start (`crypto_init()`); ausschließlich `bt_server_thread` ruft `crypto_seal()` und `crypto_open()` auf.
