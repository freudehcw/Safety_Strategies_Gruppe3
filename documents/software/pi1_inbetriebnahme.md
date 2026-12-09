# Pi 1 – Inbetriebnahme Schritt für Schritt

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5).

Diese Anleitung führt vom frisch aufgesetzten Raspberry Pi 1 bis zum Gesamttest mit Pi 2. Jeder Schritt beschreibt, **was** getan wird, **warum**, und **woran der Erfolg erkennbar ist**.

Befehle mit `pi1$` werden auf Pi 1 ausgeführt, mit `pi2$` auf Pi 2.

## Überblick: Was läuft wo?

```
 Pi 1 (pi1_app)                                    Pi 2 (pi2_app)
 ┌─────────────────────────────┐   RFCOMM Kanal 1   ┌───────────────────────┐
 │ input   (Tasten 1/2/3/q)    │   AES-256-GCM      │ Sensoren, Safety-Logik│
 │ comm    (HEARTBEAT, STOP) ──┼───────────────────►│ Motor                 │
 │         (STATUS, ACK)     ◄─┼────────────────────┤                       │
 │ display (LCD 20x4 über I2C) │                    └───────────────────────┘
 │ logging (CSV in ./logs)     │
 └─────────────────────────────┘
```

Zum Testen ohne Pi-2-Hardware stehen `pi2_app_test` (mit Simulations-HAL) sowie `mock_pi2` über TCP zur Verfügung.

## Schritt 1: Pakete installieren

```bash
pi1$ sudo ./tools/setup_pi.sh
```

**Warum:** Installiert Compiler, CMake, OpenSSL (`libssl-dev`), BlueZ (`libbluetooth-dev`) und `i2c-tools`.

**Geklappt, wenn:** Das Skript ohne Fehler endet und `cmake --version` sowie `i2cdetect -V` eine Version ausgeben.

## Schritt 2: Code holen und bauen

```bash
pi1$ cd ~
pi1$ git clone [https://github.com/freudehcw/Safety_Strategies_Gruppe3.git](https://github.com/freudehcw/Safety_Strategies_Gruppe3.git)
pi1$ cd Safety_Strategies_Gruppe3
pi1$ cmake -S . -B build
pi1$ cmake --build build -j4
pi1$ ctest --test-dir build --output-on-failure
```

**Warum:** CMake baut `pi1_app`, `pi2_app`, `pi2_app_test`, `mock_pi2` sowie die Unit-Tests.

**Geklappt, wenn:** Der Build ohne Fehler durchläuft und `ctest` `100% tests passed` meldet.

## Schritt 3: Schlüssel erzeugen und verteilen

Beide Pis benötigen **denselben** 32-Byte-Schlüssel unter `/etc/ssm/psk.bin`.

**Auf Pi 1 erzeugen** (Pi 1 läuft als normaler Benutzer, daher gehört die Datei diesem Benutzer):
```bash
pi1$ sudo tools/gen_psk.sh /etc/ssm/psk.bin
pi1$ sudo chown $USER:$USER /etc/ssm/psk.bin
pi1$ ls -l /etc/ssm/psk.bin
```

**Auf Pi 2 kopieren** (Pi 2 läuft mit `sudo`, daher gehört die Datei dort `root`):
```bash
pi1$ scp /etc/ssm/psk.bin <benutzer>@<pi2-adresse>:/tmp/psk.bin
pi2$ sudo mkdir -p /etc/ssm
pi2$ sudo install -m 600 -o root -g root /tmp/psk.bin /etc/ssm/psk.bin
pi2$ rm /tmp/psk.bin
```

**Prüfen, ob beide Schlüssel identisch sind:**
```bash
pi1$ sha256sum /etc/ssm/psk.bin
pi2$ sudo sha256sum /etc/ssm/psk.bin
```

**Geklappt, wenn:** Beide SHA-256-Prüfsummen exakt übereinstimmen und die Rechte `-rw-------` (`0600`) gesetzt sind.

**Warum diese strikte Prüfung:** Das Programm bricht den Start ab, sobald die Datei fehlt, nicht exakt 32 Byte umfasst oder Gruppen- bzw. Weltrechte besitzt (Festlegung 8). Andernfalls ist der Schlüssel für andere Systembenutzer lesbar.

## Schritt 4: Erster Funktionstest auf Pi 1 (über TCP)

```bash
# Terminal 1: simulierter Pi 2
pi1$ ./build/mock_pi2
# Terminal 2: Pi 1 über TCP, Anzeige auf der Konsole
pi1$ ./build/pi1_app --tcp --lcd-console
```

**Erwartete Ausgabe in Terminal 2:**
1. `Log-Datei: ./logs/pi1_....csv`, danach die Tastenhilfe.
2. `VERBUNDEN warte auf STATUS`, danach `SESSION xxxxxxxx aufgebaut`.
3. In der LCD-Anzeige steht `Stufe waehlen 1/2/3`. Ohne Stufenwahl werden noch keine Heartbeats gesendet.
4. Nach Drücken von `2` wechselt die Anzeige auf `Status: BETRIEB | Soll:MEDIUM Ist:MEDIUM`. Mit `q` wird Pi 1 kontrolliert beendet (`STOP gesendet` $\rightarrow$ `ACK empfangen`).

## Schritt 5: LCD anschließen und I2C aktivieren

| LCD-Modul HW-061 | Raspberry Pi 1 |
|---|---|
| VCC | Pin 2 (5 V) |
| GND | Pin 6 (GND) |
| SDA | Pin 3 (GPIO 2) |
| SCL | Pin 5 (GPIO 3) |

*(Verkabelung nur im spannungsfreien Zustand vornehmen; ein 3,3-V-↔-5-V-Pegelwandler ist empfohlen.)*

```bash
pi1$ sudo raspi-config nonint do_i2c 0
pi1$ sudo usermod -aG i2c $USER
pi1$ sudo reboot
pi1$ i2cdetect -y 1
```

**Geklappt, wenn:** `i2cdetect` die Adresse `27` (oder `3f`, dann später `--lcd-addr 0x3f` übergeben) anzeigt.

## Schritt 6: Bluetooth koppeln

Beide Programme verlangen für RFCOMM die Sicherheitsstufe `BT_SECURITY_HIGH`. Eine Verbindung ist deshalb nur zwischen Geräten möglich, die **mit Bestätigung des Zahlencodes** gekoppelt wurden. Mit `agent on` und `default-agent` fragt `bluetoothctl` beim Koppeln auf beiden Pis `Confirm passkey 123456 (yes/no)`. Die Zahl muss auf beiden Seiten gleich sein und auf **beiden** Pis mit `yes` bestätigt werden.

```bash
# Auf Pi 2: Bluetooth-Adresse auslesen und sichtbar schalten
pi2$ bluetoothctl show | head -1        # z. B. Controller DC:A6:32:AA:BB:CC
pi2$ bluetoothctl
[bluetooth]# power on
[bluetooth]# agent on
[bluetooth]# default-agent
[bluetooth]# discoverable on
[bluetooth]# pairable on

# Auf Pi 1: Suchen, koppeln und vertrauen
pi1$ bluetoothctl
[bluetooth]# power on
[bluetooth]# agent on
[bluetooth]# default-agent
[bluetooth]# scan on
[bluetooth]# scan off
[bluetooth]# pair DC:A6:32:AA:BB:CC
[bluetooth]# trust DC:A6:32:AA:BB:CC
[bluetooth]# quit
```
Anschließend auf Pi 2 ebenfalls `trust <Adresse von Pi 1>` ausführen sowie `discoverable off` und `pairable off` setzen, damit sich kein weiteres Gerät koppeln kann.

Wurden die Pis früher ohne Bestätigung des Zahlencodes gekoppelt, schlägt der Verbindungsaufbau jetzt fehl. Dann auf beiden Pis mit `remove <Adresse der Gegenseite>` entkoppeln und neu koppeln.

Die Bluetooth-Adresse von Pi 1 wird für den Start von Pi 2 gebraucht (Option `--peer`):

```bash
pi1$ bluetoothctl show | head -1        # z. B. Controller DC:A6:32:11:22:33
```

## Schritt 7: Gesamttest mit Pi 2

**Voraussetzungen auf Pi 2** (einmalig, `tools/setup_pi.sh` erledigt das erste automatisch):

* **Hardware-Watchdog freigeben:** Raspberry Pi OS „Trixie“ belegt `/dev/watchdog` über systemd. Dann bricht `pi2_app` mit `Hardware-Watchdog (/dev/watchdog) nicht verfuegbar` ab.
  ```bash
  pi2$ sudo mkdir -p /etc/systemd/system.conf.d
  pi2$ printf '[Manager]\nRuntimeWatchdogSec=0\n' | sudo tee /etc/systemd/system.conf.d/ssm-watchdog.conf
  pi2$ sudo systemctl daemon-reexec
  pi2$ systemctl show -p RuntimeWatchdogUSec     # muss 0 sein
  ```
* **Genug Platz auf der SD-Karte:** mindestens 16-GB-Karte verwenden. Ist die Karte voll, brechen `git` und der Build mittendrin ab (`df -h /` prüfen). Platz schaffen z. B. mit `sudo apt clean` und durch Löschen alter VS-Code-Server-Versionen unter `~/.vscode-server/cli/servers/` (nicht die gerade verwendete).

Pi 2 muss für eingehende Verbindungen erreichbar sein (`connectable`). Ohne diese Einstellung scheitert der Verbindungsaufbau von Pi 1 mit `errno=112` (`Host is down`), obwohl die Pis gekoppelt sind. Die Einstellung geht beim Neustart verloren und muss daher nach jedem Neustart von Pi 2 erneut gesetzt werden:

```bash
pi2$ sudo btmgmt connectable on
pi2$ sudo btmgmt info | grep "current settings"   # muss "connectable" enthalten
```

```bash
pi2$ sudo ./build/pi2_app --peer DC:A6:32:11:22:33     # Adresse von Pi 1
pi1$ ./build/pi1_app --bt-addr DC:A6:32:AA:BB:CC       # Adresse von Pi 2
```

Das System arbeitet nun über Bluetooth RFCOMM (Kanal 1) mit verschlüsselter, authentisierter Funkverbindung, AES-256-GCM auf Anwendungsebene und Ausgabe auf dem I2C-LCD. Pi 2 nimmt nur Verbindungen von der mit `--peer` angegebenen Adresse an. Ohne `--peer` startet Pi 2 mit einer Warnung, nimmt jede gekoppelte Gegenstelle an und trennt eine Verbindung, über die 5 s lang keine gültige Nachricht kommt.

## Fehlersuche

| Meldung | Ursache und Lösung |
|---|---|
| `Rechte der Schluesseldatei weiter als 0600` | `chmod 600 /etc/ssm/psk.bin` |
| `Schluesseldatei fehlt oder ist nicht lesbar` | Pfad und Eigentümer prüfen (`ls -l /etc/ssm/psk.bin`) |
| `VERWORFEN Tag ungueltig`, `VERBINDUNG_VERLOREN Schluessel falsch?` | Schlüssel auf Pi 1 und Pi 2 sind verschieden (`sha256sum /etc/ssm/psk.bin` auf beiden vergleichen) |
| `VERBINDUNGSAUFBAU fehlgeschlagen` | Läuft `pi2_app`? Stimmt `--bt-addr`? Ist Bluetooth gekoppelt (`bluetoothctl info`)? |
| `VERBINDUNGSAUFBAU` schlägt trotz Kopplung fehl | Kopplung ohne Bestätigung des Zahlencodes; `BT_SECURITY_HIGH` verlangt eine Kopplung mit Zahlencode. Auf beiden Pis `remove` und neu koppeln (Schritt 6). Der genaue Fehlercode steht als `errno` im Log. |
| `VERBINDUNGSAUFBAU ... errno=112` (`Host is down`) | Pi 2 ist nicht `connectable`: auf Pi 2 `sudo btmgmt connectable on` (Schritt 7) |
| `VERBINDUNGSAUFBAU ... errno=13` (`Permission denied`) | Veraltete Kopplung (z. B. nach Neuinstallation einer Seite): auf beiden Pis `remove <Adresse>` und neu koppeln (Schritt 6) |
| Pi 2: `Hardware-Watchdog (/dev/watchdog) nicht verfuegbar` | systemd belegt den Watchdog (`systemctl show -p RuntimeWatchdogUSec` ≠ 0): Voraussetzungen in Schritt 7 |
| Pi 2: `FEHLER / SENSOR`, obwohl frei | Wackelkontakt an einem HC-SR04 oder am Spannungsteiler; Sensoren parallel ausrichten. Werte stehen im Log von Pi 1 (Spalten `d1_mm`, `d2_mm`) |
| Motor bleibt trotz `BETRIEB` stehen oder brummt | Batterieleitungen fest (gelötet)? Frequenz `MOTOR_PWM_FREQ_HZ` (10 kHz) prüfen, siehe [abweichungen.md](abweichungen.md) |
| Pi 2: `Verbindung abgewiesen: Gegenstelle ist nicht Pi 1` | `--peer` enthält nicht die Adresse von Pi 1 (`bluetoothctl show` auf Pi 1) |
| `LCD_AUSFALL Initialisierung` | `i2cdetect -y 1`, Verkabelung, `--lcd-addr` und Gruppe `i2c` prüfen |
| Terminal zeigt keine Eingaben mehr | Nach hartem Abbruch blind `reset` tippen und Enter drücken |
