# Safe Speed Monitoring (SSM) – Gruppe 3

Zwei-Rechner-Sicherheitsdemonstrator zur abstandsabhängigen Geschwindigkeitsbegrenzung und Notabschaltung eines Gleichstrommotors.

* **Raspberry Pi 1 (`pi1_host`):** Bedien-, Anzeige- und Logging-Einheit (Tastaturwahl der Sollstufe, 20×4 I2C-LCD, CSV-Logging) – *nicht sicherheitsrelevant*.
* **Raspberry Pi 2 (`pi2_safety`):** Echtzeit-Sicherheitssteuerung (`SCHED_FIFO`) mit zwei phasenversetzten HC-SR04-Ultraschallsensoren (Plausibilisierung P1–P4), TB6612FNG-Motoransteuerung und Hardware-Watchdog – *sicherheitsrelevant (fail-safe)*.
* **Kommunikation (`common`):** Authentifiziert und verschlüsselt über AES-256-GCM (OpenSSL) mit Session-ID und monotonen Sequenznummern via Bluetooth RFCOMM (Produktivbetrieb) oder TCP (Testbetrieb).

Detaillierte Informationen zur Softwarearchitektur, zum Zustandsautomaten und zum Soll-Ist-Abgleich finden sich unter [`docs/`](docs/).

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

### 4. Starten
* **Raspberry Pi 2 (Safety Controller, benötigt `root` für GPIO, `SCHED_FIFO`, `mlockall` & Watchdog):**
  ```bash
  sudo ./build/pi2_app --key /etc/ssm/psk.bin
  ```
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

### 3. LaTeX-Designdokument bauen
```bash
cd docs
make
```
