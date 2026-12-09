# Testprotokoll Gesamtsystem am Aufbau

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5).

| | |
|---|---|
| Datum | 09.12.2026 |
| Stand | Branch `bt-changes` (Commit `33074a8`, Motor-PWM 10 kHz) |
| Pi 1 | Raspberry Pi 5, `pi1_app --bt-addr <Pi 2>`, LCD über I2C |
| Pi 2 | Raspberry Pi 4B, `pi2_app --peer <Pi 1>` bzw. Testprogramm `pi2_app_test`, Hardware-Watchdog aktiv |
| Verbindung | Bluetooth RFCOMM, `BT_SECURITY_HIGH`, AES-256-GCM |
| Nachweis | Konsolenausgabe von Pi 2 (Zustandswechsel mit d1/d2 und Zeit der letzten gültigen Nachricht), CSV-Log von Pi 1 |

Vor dem Test: `ctest` auf Pi 1 (4/4 bestanden, inkl. Integrationstests) und Pi 2 (3/3 bestanden).

## Ergebnisse

| Test | Durchführung | Beobachtung (Pi 2) | Ergebnis |
|---|---|---|---|
| **TC-01** Sensor verdecken | Ein Sensor mit der Hand abgedeckt | Sensor ohne gültigen Wert (`65535`) → `FEHLER / SENSOR`, Motor AUS | bestanden |
| **TC-01a** Wert außerhalb 2–400 cm (P1) | `pi2_app_test`: `force 1 5000` | `d1` ungültig → `FEHLER / SENSOR`, Motor AUS; nach `unforce 1` wieder `BETRIEB` | bestanden |
| **TC-01b** Sprung > 0,2 cm/ms (P2) | `pi2_app_test`: `force 1 900` bei realen 58 cm | im ersten Zyklus `d1` ungültig (P2) → `FEHLER / SENSOR`; danach gültig, aber > 5 cm Abweichung → nach einem Zyklus Toleranz wieder `FEHLER` (P3) | bestanden |
| **TC-02** Abweichung > 5 cm (P3) | Objekt nur vor einem Sensor | `d1=98 / d2=165 mm` und `d1=1055 / d2=953 mm` → `FEHLER / SENSOR`, Motor AUS; eine einzelne abweichende Messung führt noch nicht zur Abschaltung | bestanden |
| **TC-03** Verbindungsverlust | `pi1_app` mit `kill -STOP` angehalten (Verbindung bleibt offen) | letzte gültige Nachricht 1923212,950 ms, `FEHLER / KOMMUNIKATION` und Motor AUS bei 1923539,892 ms → **326,9 ms** (Grenze 350 ms) | bestanden |
| **TC-04** Daten veraltet (P4) | `pi2_app_test`: `block 1 200` | `FEHLER / DATENALTER`, Motor AUS; danach wieder `BETRIEB` | bestanden |
| **TC-05** Objekt im Sicherheitsabstand | Objekt langsam angenähert, je Stufe | HIGH: Stopp bei d_min 79,2 cm (Grenze 80 cm); MEDIUM: 49,4 cm (50 cm); LOW: 29,5 cm (30 cm) | bestanden |
| **TC-06** Programmende | `q` auf Pi 1 | `STOP` gesendet → Pi 2 `SHUTDOWN` nach 65 ms → `ACK` → beide Programme beendet; Pi 2 sendet `ACK` erst nach bestätigtem Motor AUS | bestanden |
| **TC-07** Wiederanlauf | nach TC-05 Objekt entfernt; nach TC-03 `kill -CONT` | jeweils ohne Quittierung `BETRIEB` mit der angeforderten Stufe (z. B. MEDIUM bei 734 mm, LOW bei 450 mm, LOW nach Verbindungsverlust) | bestanden |
| **TC-08** Spoofing | nicht über Bluetooth einspeisbar | abgedeckt durch die Integrationstests `tests/e2e/run_e2e.py` (über TCP, gleiche Protokoll- und Kryptografie-Implementierung) | bestanden (Integrationstest) |
| **TC-09** Replay | nicht über Bluetooth einspeisbar | wie TC-08 | bestanden (Integrationstest) |

## Messungen

| Messung | Bezug | Ergebnis |
|---|---|---|
| Zykluszeit Safety-Logik | SAF-06 | `pi2_app_test`, 1415 Zyklen (≈ 70 s): 0 Überschreitungen, größte Verspätung 105 µs |
| PWM-Stufen | SAF-07 | aus den PWM-Registern von Pi 2 gelesen (kein Oszilloskop): `RNG1 = 37500` (10 kHz), LOW 40,0 %, MEDIUM 65,0 %, HIGH 90,0 % |
| Nachlaufzeit | SAF-10 | **Schätzung**, eine Messung auf HIGH per Handy-Video (`run 3 5`): Rad dreht ab 0,60 s, steht bei 5,94 s; Abschaltung bei ≈ 5,60 s → Nachlauf ≈ 0,3–0,4 s |

**Bewertung der Sicherheitsabstände (Abschätzung):** Messung (60 ms) + Safety-Zyklus (50 ms) + Nachlauf (≈ 0,35 s) ≈ 0,46 s. Bei angenommenen 0,6–0,7 m/s auf HIGH (TT-Getriebemotor, Rad 65 mm, ca. 200 U/min bei 6 V, nicht gemessen) entspricht das rund 30 cm und liegt unter dem Sicherheitsabstand von 80 cm. Für LOW und MEDIUM ist die Reserve größer. Eine Messung der tatsächlichen Geschwindigkeit steht aus.

## Beobachtungen

* **Sensoren ohne Echo:** Bei schrägen oder unebenen Flächen (z. B. Hand) und bei freier Sicht über 1 m liefern die HC-SR04 gelegentlich kein Echo. Die Safety-Logik schaltet jeweils ab und gibt erst bei gültigen Werten wieder frei.
* **Watchdog:** Beim versehentlichen Schließen der Remote-Verbindung wurde `pi2_app` hart beendet (`SIGHUP`). Der Hardware-Watchdog setzte Pi 2 zurück, der Motor war aus.
* **Motor-PWM:** Mit 20 kHz blieb der Motor am Aufbau nach einiger Zeit stehen, obwohl die PWM-Register unverändert waren. Mit 10 kHz läuft er auf allen Stufen zuverlässig (siehe [abweichungen.md](abweichungen.md)).
