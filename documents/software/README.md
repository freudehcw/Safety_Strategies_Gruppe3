# Software-Dokumentation – Safe Speed Monitoring (SSM)

High-Level-Dokumentation zur Software des Zwei-Rechner-Sicherheitsdemonstrators. Das verbindliche Gesamtdesign steht im Designdokument (`documents/designdoc-safety/Campus26_Gruppe3_Designdokument.pdf`), die Vorgaben der Lehrveranstaltung in `documents/vorgaben/`. Installation, Build und Schnellstart sind im [`README.md`](../../README.md) im Wurzelverzeichnis beschrieben.

## Systemarchitektur und Datenfluss

![Architektur- und Datenflussdiagramm](dataflow.jpeg)

## Doxygen-Code-Dokumentation (Detailtiefe)

Die detaillierte Dokumentation aller Funktionen, Strukturen, Makros und Parameter wird automatisiert via Doxygen erzeugt:
* **Raspberry Pi 1 (`pi1_host`):** [Doxygen-HTML öffnen](pi1_host/html/index.html)
* **Raspberry Pi 2 (`pi2_safety`):** [Doxygen-HTML öffnen](pi2_safety/html/index.html)

## High-Level-Dokumente (Modulübersicht)

### Übergreifend
| Datei | Inhalt |
|---|---|
| [abweichungen.md](abweichungen.md) | Soll-Ist-Abgleich: Dokumentierte Abweichungen, Präzisierungen und Erweiterungen gegenüber dem Designdokument |
| [offene_punkte.md](offene_punkte.md) | Offene Messungen am Aufbau, offene Doku-Aufgaben und bewusst nicht umgesetzte Punkte |
| [testprotokoll.md](testprotokoll.md) | Gesamttest am Aufbau vom 09.12.2026: TC-01 bis TC-09, Zykluszeit, PWM-Stufen, Nachlauf (Schätzung) |

### Raspberry Pi 1 (Bedienung, LCD, Logging, Client)
| Datei | Inhalt |
|---|---|
| [pi1_ueberblick.md](pi1_ueberblick.md) | Module (`pi1_host/` & `common/`), Threads, gemeinsame Daten, Ablauf, Designentscheidungen und MISRA-C:2012-Nachweis |
| [pi1_kommunikation.md](pi1_kommunikation.md) | Kommunikations-Thread (Phasen, Prüfreihenfolge, Session, AES-256-GCM, RFCOMM) mit Prüfungsfragen |
| [pi1_bedienung_anzeige_logging.md](pi1_bedienung_anzeige_logging.md) | Tastaturbedienung, LCD-Anzeige (HD44780/PCF8574) und CSV-Logging mit Prüfungsfragen |
| [pi1_inbetriebnahme.md](pi1_inbetriebnahme.md) | Schritt-für-Schritt-Inbetriebnahme auf Raspberry Pi 1 und Gesamttest mit Pi 2 |

### Raspberry Pi 2 (Sensoren, Safety-Logik, Motor, Server)
Zum Einlesen in dieser Reihenfolge:
| Datei | Inhalt |
|---|---|
| [pi2_ueberblick.md](pi2_ueberblick.md) | Systemüberblick, Module, Threads, gemeinsame Daten, Ablauf von Start bis Ende und MISRA-C:2012-Nachweis |
| [pi2_safety_sensoren.md](pi2_safety_sensoren.md) | Safety-Logik (50-ms-Zyklus, P1–P4, Watchdog-Bedingung) und Sensorik (HC-SR04, Phasenversatz, Testmodus) |
| [pi2_motor_kommunikation.md](pi2_motor_kommunikation.md) | Motorsteuerung, TB6612FNG-HAL, Hardware-Watchdog und Kommunikationsserver (AES-256-GCM, STOP/ACK) |
