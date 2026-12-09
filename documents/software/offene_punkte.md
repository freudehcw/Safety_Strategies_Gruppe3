# Offene Punkte

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5).

Stand: 09.12.2026. Erledigte Punkte werden hier gestrichen bzw. in die jeweilige Dokumentation übernommen. Ergebnisse des Gesamttests: [testprotokoll.md](testprotokoll.md).

## Messungen am Aufbau

| Punkt | Bezug | Stand |
|---|---|---|
| Nachlaufzeit genauer messen (mehrere Messungen, alle Stufen) und Geschwindigkeit des Motors messen | SAF-10 | Bisher eine Schätzung auf HIGH (≈ 0,3–0,4 s); die Bewertung der Sicherheitsabstände beruht auf einer angenommenen Geschwindigkeit |

## Technische Punkte

| Punkt | Beschreibung |
|---|---|
| `connectable` auf Pi 2 | `sudo btmgmt connectable on` gilt nur bis zum Neustart und muss derzeit von Hand gesetzt werden ([pi1_inbetriebnahme.md](pi1_inbetriebnahme.md), Schritt 7). |

## Dokumentation und Abschluss

| Punkt | Beschreibung |
|---|---|
| Doxygen-Dokumentation neu erzeugen | `tools/doxygen.sh` mit doxygen 1.14 (Version der bisherigen Ausgabe); die erzeugte Doku enthält noch die alten Platzhalter `<Name>`. |
| Merge `bt-changes` → `main` | Pull Request mit Prüfung durch ein zweites Gruppenmitglied. |
