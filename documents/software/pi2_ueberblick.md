# Pi 2 – Überblick, Ablauf und MISRA-Konformität (`pi2_safety`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Fable 5.2 und Claude Opus 5.5), geprüft von: <Name>

## 1. Aufgabe und Einordnung

Raspberry Pi 2 (`pi2_app`) bildet die sicherheitsrelevante Echtzeitsteuerung. Er misst mit zwei Ultraschallsensoren (HC-SR04) den Abstand zum Gefahrenbereich, plausibilisiert die Messwerte, trifft alle 50 ms die Safety-Entscheidung und steuert den Gleichstrommotor über den Motortreiber TB6612FNG. Pi 1 liefert ausschließlich die Soll-Fahrstufe und zeigt den Zustand an. Fällt Pi 1 oder die Verbindung aus, schaltet Pi 2 selbstständig ab.

Verweise in den Pi-2-Dokumenten beziehen sich auf das Designdokument: Anforderungen (`SAF`, `SEC`), Hazards (`H`), Plausibilitätsprüfungen (`P`), Bedrohungen (`T`) und Testfälle (`TC`).

Weiterführende Detaildokumente:
* [Safety-Logik und Sensoren](pi2_safety_sensoren.md)
* [Motorsteuerung, HAL und Kommunikation](pi2_motor_kommunikation.md)
* [Soll-Ist-Abgleich und Abweichungen zum Designdokument](abweichungen.md)

---

## 2. Module und Begriffe

| Datei | Aufgabe | Bezug |
|---|---|---|
| `src/pi2_safety/main_pi2.c` | Startprüfungen, `mlockall`, Thread-Verwaltung, Protokoll der Zustandswechsel, Beenden | SAF-02, SAF-09 |
| `src/pi2_safety/testmode.c` | Nur in `pi2_app_test`: Testkonsole (Fehlereinspeisung, Nachlaufmessung) und Test-Log | Abschnitt 2.10, SAF-06, SAF-10 |
| `src/pi2_safety/safety_logic.c` | Safety-Entscheidung je Zyklus, Quervergleich P3, Datenalter P4, Zustandsautomat | SAF-06, SAF-08, SAF-11 |
| `src/pi2_safety/sensors.c` | Zwei phasenversetzte Sensor-Threads, Einzelprüfungen P1 und P2 | SAF-03, SAF-04 |
| `src/pi2_safety/motor.c` | Umsetzung der freigegebenen Stufe, Selbstabschaltung bei Ausbleiben der Safety-Logik | SAF-01, SAF-07 |
| `src/pi2_safety/bt_server.c` | Empfang, Prüfung und Versand der Nachrichten (RFCOMM / TCP), Adressprüfung der Gegenstelle, Zeitgrenzen der Verbindung | SAF-05, SEC-02, SEC-03 |
| `src/pi2_safety/shared.c` | Gemeinsame Datensätze mit je einem Mutex (`PTHREAD_PRIO_INHERIT`) | Abschnitt 2.7 |
| `src/pi2_safety/watchdog.c` | Hardware-Watchdog des Raspberry Pi (`/dev/watchdog`) | Ergänzung |
| `src/pi2_safety/hal.h` / `hal_pigpio.c` / `hal_sim.c` | Hardware-Abstraktion für GPIO/PWM (`pigpio`) bzw. PC-Simulation | Abschnitt 2.13 |
| `src/pi2_safety/pi2_config.h` | Pins, Takte, PWM-Stufen, Sicherheitsabstände, Thread-Prioritäten | SAF-07, Abschnitt 2.13 |
| `src/common/` | Gemeinsamer Code mit Pi 1: Nachrichtenformat, AES-256-GCM, Session, Transport (inkl. Bluetooth-Sicherheitsstufe), Signal-Handler, Klartextnamen, Zeitbasis | SEC-01 bis SEC-03 |

### Zentrale Begriffe

| Begriff | Bedeutung |
|---|---|
| **HAL** | Hardware-Abstraktion: kapselt alle GPIO- und PWM-Zugriffe hinter `hal.h`, sodass derselbe Kern auf dem Pi und in der PC-Simulation läuft. |
| **Snapshot** | Lokale Kopie eines gemeinsamen Datensatzes; der Leser arbeitet ausschließlich auf der Kopie, der Mutex ist nur während des Kopierens gesperrt. |
| **Generation** | Monoton steigender Zähler in `safety_state`; daran erkennt die Motorsteuerung neue Entscheidungen und die Safety-Logik, ob der Motor-Thread Schritt hält. |
| **`SCHED_FIFO` & Prioritätsvererbung** | Echtzeit-Scheduling (höhere Priorität verdrängt niedrigere sofort) kombiniert mit `PTHREAD_PRIO_INHERIT` gegen Prioritätsinversion. |
| **Magic Close** | Das Zeichen `'V'` vor dem Schließen von `/dev/watchdog`; ohne dieses Zeichen löst der Hardware-Watchdog trotz Schließen einen Reset aus. |

---

## 3. Threads und gemeinsame Daten

Es existieren vier gemeinsame Datensätze: `sensor_data[2]`, `comm_data`, `safety_state` und `motor_status`. Für alle gilt:
* Genau ein Thread schreibt; jeder Datensatz hat einen eigenen Mutex mit Prioritätsvererbung.
* Kein Thread hält zwei Mutexe gleichzeitig (Deadlock-Freiheit).
* Schlägt ein Lesezugriff fehl, liefert `shared.c` einen genullten Datensatz („ungültig“ bzw. `INIT` $\rightarrow$ Motor AUS).
* `safety_state` besitzt zusätzlich eine Condition-Variable, um die Motorsteuerung sofort nach jedem Safety-Zyklus ohne Wartezeit zu wecken.

| Thread | Priorität (`SCHED_FIFO`) | Takt / Trigger | schreibt | liest |
|---|---|---|---|---|
| `safety_thread` | 80 | 50 ms (`TIMER_ABSTIME`) | `safety_state`, Watchdog | `sensor_data[2]`, `comm_data`, `motor_status` |
| `motor_thread` | 70 | bei neuem `safety_state` (max. 50 ms) | Motorausgänge, `motor_status` | `safety_state` |
| `sensor_thread` (1 & 2) | 60 | 60 ms (30 ms phasenversetzt) | `sensor_data[i]` | – |
| `bt_server_thread` | 40 | `poll` (max. 50 ms) / 100 ms TX | `comm_data` | `safety_state`, `sensor_data[2]`, `motor_status` |
| `main` | normal | 10 ms | Konsolenlog der Zustandswechsel | `safety_state` |

---

## 4. Ablauf von Start bis Ende

1. **Aufruf:** `pi2_app [--tcp PORT | --peer ADRESSE] [--key PFAD] [--no-watchdog]`. Im Betrieb über Bluetooth gehört `--peer <Adresse von Pi 1>` dazu; ohne startet Pi 2 mit Warnung.
2. **Voraussetzungen:** Prüfung der Sicherheitsabstände ($S_{\text{LOW}} < S_{\text{MEDIUM}} < S_{\text{HIGH}}$), Root-Rechte und des 32-Byte-Schlüssels (`--key`, Standard `/etc/ssm/psk.bin`, Rechte `0600`, SEC-01). Fehlt etwas, startet Pi 2 nicht.
3. **Hardware:** `hal_init()` setzt zuerst `STBY`, `AIN1`, `AIN2` und `PWM` auf AUS, danach werden die Sensor-Pins eingerichtet (SAF-02).
4. **Initialisierung:** Signal-Handler, gemeinsame Daten, lauschender Socket, Speichersperre (`mlockall(MCL_CURRENT | MCL_FUTURE)`) und Hardware-Watchdog (`watchdog_open()`).
5. **Threads & Betrieb:** Die Echtzeit-Threads starten. Die Safety-Logik liefert `FEHLER`, bis beide Sensoren gültig sind und ein gültiger Heartbeat von Pi 1 vorliegt. `main` protokolliert jeden Wechsel von Zustand, Fehlercode oder Stufe.
6. **Kontrolliertes Beenden (`STOP`, `SIGINT`, `SIGTERM`):** `safety_logic` wechselt in `SHUTDOWN`, die Motorsteuerung schaltet ab und bestätigt `LEVEL_OFF` in `motor_status`. Kam das `STOP` von Pi 1, sendet `bt_server` erst danach das `ACK` (SAF-09). Abschließend werden Threads, Socket, Kryptografie, Hardware und Watchdog (`Magic Close`) freigegeben. Konnte der Motor nicht abgeschaltet werden, bleibt der Watchdog offen und erzwingt einen Reset.

### Betriebshinweise
* Ohne Echo innerhalb von 4 m bleibt das System in `FEHLER / SENSOR` (Rückwand im Messbereich erforderlich).
* Pi 1 sendet erst Heartbeats nach Stufenwahl; bis dahin steht Pi 2 beabsichtigt in `FEHLER / KOMMUNIKATION`.
* `--no-watchdog` ist ausschließlich für die Entwicklung gedacht; ohne Watchdog läuft eine aktive Hardware-PWM nach einem Prozessabsturz weiter.

---

## 5. MISRA-C:2012-Konformitätsnachweis

Geprüft gegen die neun verpflichtenden Regeln gemäß Projektfestlegung (`documents/vorgaben/MISRA_C_verpflichtende_Regeln.pdf`), nicht gegen die gesamte Kategorie „Mandatory“ von MISRA C:2012.
**Geltungsbereich:** `src/pi2_safety/` und `tests/test_pi2.c`. Der gemeinsame Code in `src/common/` sowie `src/pi1_host/` wurde nach denselben Prinzipien entwickelt und ergänzend mit dem `cppcheck`-MISRA-Addon geprüft (`Rule 14.2`, `Rule 15.1` ohne Befund). Befunde zu Regeln außerhalb der neun Pflichtregeln (z. B. `Rule 21.6` für `<stdio.h>`-Diagnoseausgaben) wurden gemäß Gruppenfestlegung nicht bearbeitet.

| Regel | Inhalt | Status | Nachweis |
|---|---|---|---|
| **Dir 2.1** | Übersetzung ohne Fehler | erfüllt | GCC mit `-std=c11 -Wall -Wextra -Wpedantic -Wshadow -Werror` ohne Fehler/Warnungen (Raspberry Pi und PC-Simulation). |
| **Dir 3.1** | Rückverfolgbarkeit zu Anforderungen | erfüllt | Kommentare verweisen auf SAF, SEC, H, P, T und TC; Erweiterungen gegenüber dem Designdokument sind in [abweichungen.md](abweichungen.md) dokumentiert. |
| **Dir 4.1** | Laufzeitfehler minimieren | erfüllt | Zeiger- und Bereichsprüfungen vor jedem Zugriff/Cast, keine dynamische Speicherverwaltung im Anwendungscode zur Laufzeit (216 Unit-Test-Prüfungen in `test_pi2.c`, 18 Integrationstests in `tests/e2e/run_e2e.py`). |
| **Dir 4.6** | Typen mit fester Breite | erfüllt (mit Ausnahmen) | Durchgehend `<stdint.h>`-Typen, `bool`, `size_t`, `char_t` (Ausnahmen siehe unten). |
| **Dir 4.7** | Fehlerinformationen auswerten | erfüllt (Projektliste) | Alle eigenen `int32_t`-Rückgaben sowie POSIX- und `pigpio`-Fehlercodes werden ausgewertet (Ausnahmen siehe unten). |
| **Dir 4.10** | Include-Guards | erfüllt | Eindeutige `#ifndef NAME_H` / `#define NAME_H` in allen Headern. |
| **Dir 4.11** | Bibliotheksargumente prüfen | erfüllt | Längenprüfungen vor `memcpy`/`memmove`, `strtol` mit `errno`- und Endzeigerprüfung, Bereichsprüfung vor Index- und PWM-Übergaben (`1..1000`). |
| **Rule 14.2** | Wohlgeformte `for`-Schleifen | erfüllt | Ohne Befund im `cppcheck`-MISRA-Addon sowie manueller Durchsicht. Die zuvor in `main_pi1.c` vorhandene Schleife mit `&& (result == 0)` in der Bedingung ist mit `common/app_signals.c` entfallen. |
| **Rule 15.1** | Kein `goto` | erfüllt | Kein `goto` im Code (`cppcheck` ohne Befund). |

### Dokumentierte Abweichungen (Deviations)
* **Dir 4.1 (Kryptografie-Bibliothek in `common/crypto_utils.c`):** `crypto_init()` allokiert beim Programmstart einmalig zwei `EVP_CIPHER_CTX`-Strukturen über OpenSSL; während des zyklischen Betriebs findet keine Speicherallokation statt.
* **Dir 4.6 (Standard-Basistypen):** `typedef char char_t;` in `types.h` (Ausnahme 1), `main(int argc, char **argv)` / `main(void)` (Ausnahmen 2–4) sowie durch `<signal.h>` bzw. `pigpio.h` vorgegebene Callback-Signaturen.
* **Dir 4.7 (Ignorierte Rückgabewerte):** `printf`/`fprintf`/`fflush`/`snprintf` (reine Diagnose-/Anzeigeausgaben außerhalb der Safety-Logik), `close` im Aufräumpfad, `pthread_mutex_unlock`/`pthread_cond_broadcast` (nach erfolgreichem Lock desselben Threads), `signal`/`raise`/`gpioWrite` im Notabschaltpfad (`on_fatal`/`hal_motor_emergency_off`), `shared_state_wait`/`atomic_fetch_add` (Rückgabewert ist kein Fehlercode) sowie `memset`/`memcpy`/`memmove`/`strncpy` (liefern den Zielzeiger).
