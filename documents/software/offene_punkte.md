# Offene Punkte

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5), geprüft von: <Name>

Stand: 09.12.2026. Erledigte Punkte werden hier gestrichen bzw. in die jeweilige Dokumentation übernommen.

## Messungen und Tests am Aufbau

| Punkt | Bezug | Stand |
|---|---|---|
| Gesamttest TC-01 bis TC-09 auf echter Hardware (Pi 1 ↔ Pi 2 über Bluetooth) mit Protokoll | Testplan Designdokument | Grundfunktion erfolgreich, Protokoll fehlt |
| Reaktionszeit bei Verbindungsverlust messen (TC-03, ≤ 350 ms) | SAF-05 | offen |
| Zykluszeiten im Dauerbetrieb aufzeichnen (Safety-Zyklus 50 ms, Messperiode 60 ms) | SAF-06 | offen |
| PWM-Stufen 40 / 65 / 90 % am Motor nachweisen | SAF-07 | Stufen laufen (mit Elko), Messung fehlt |
| Nachlaufzeit des Motors messen und Sicherheitsabstände 30 / 50 / 80 cm bestätigen | SAF-10 | offen |

## Technische Punkte

| Punkt | Beschreibung |
|---|---|
| Timeout Verbindungsaufbau Pi 1 | `PI1_CONNECT_TIMEOUT_MS` = 5 s liegt knapp unter dem Bluetooth-Page-Timeout (5,12 s). Ein Verbindungsaufbau kann so abgebrochen werden, kurz bevor er gelingen würde. Entscheidung offen (z. B. 10 s). |
| `connectable` auf Pi 2 | `sudo btmgmt connectable on` gilt nur bis zum Neustart und muss derzeit von Hand gesetzt werden ([pi1_inbetriebnahme.md](pi1_inbetriebnahme.md), Schritt 7). |
| MISRA-Bericht neu erzeugen | `tools/check-misra.sh` prüft jetzt auch `src/pi2_safety`; der Bericht in `documents/misra/` muss auf dem Pi neu erzeugt werden (cppcheck nötig). |

## Dokumentation

| Punkt | Beschreibung |
|---|---|
| STRIDE-Text | Nennt für schweigende Verbindungen ca. 1 s; umgesetzt sind 5 s ohne `--peer` und 200 ms für einen angefangenen Frame (siehe [abweichungen.md](abweichungen.md)). |
| Review-Vermerk | In den Quell- und Doku-Dateien steht noch `geprueft von: <Name>`. |
| README Hardware-Tests | Der Hinweis, dass Bluetooth nicht abgedeckt ist, wird nach dem dokumentierten Gesamttest angepasst. |
