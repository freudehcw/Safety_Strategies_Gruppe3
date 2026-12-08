# Pi 2 – Safety-Logik und Sensoren (`safety_logic.c`, `sensors.c`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Fable 5.2 und Claude Opus 5.5), geprüft von: <Name>

---

## Teil A: Safety-Logik (`safety_logic.c`)

### 1. Aufgabe und Testbarkeit
Der Safety-Thread bestimmt alle 50 ms den Zustand von Pi 2 und die freigegebene Fahrstufe (SAF-06)[cite: 9]. Die Entscheidungslogik ist in `safety_evaluate()` gekapselt – diese reine Funktion greift weder auf Hardware noch auf die Systemuhr oder Mutexe zu und ist vollständig über Unit-Tests (`tests/test_pi2.c`) abgedeckt[cite: 9].

### 2. Ablauf eines 50-ms-Zyklus
1. **Watchdog:** Bedient `/dev/watchdog` (`WDIOC_KEEPALIVE`), sofern die Motorsteuerung aktuell ist[cite: 9].
2. **Snapshots & Zeit:** Kopiert `sensor_data[0]`, `sensor_data[1]` und `comm_data` und liest danach die monotone Zeit (`CLOCK_MONOTONIC`), damit kein Zeitstempel in der Zukunft liegt[cite: 9].
3. **Auswertung:** `safety_evaluate()` prüft in der strengen Reihenfolge des Designdokuments (SAF-06, Abschnitt 2.3)[cite: 9]:

| Schritt | Prüfung | Ergebnis bei Fehlschlag |
|---|---|---|
| 1 | `STOP` von Pi 1 oder lokales Beendigungssignal | `SHUTDOWN` (Endzustand) |
| 2 | Beide Sensorwerte gültig (P1, P2) und Quervergleich P3 erfüllt | `FEHLER` / `ERR_SENSOR` |
| 3 | Nachricht vorhanden, höchstens 300 ms alt, Stufe gültig | `FEHLER` / `ERR_KOMMUNIKATION` |
| 4 | Beide Sensorwerte höchstens 150 ms alt (P4) | `FEHLER` / `ERR_DATENALTER` |
| 5 | Sicherheitsabstand $S$ zur gewählten Stufe bestimmen | `FEHLER` / `ERR_KOMMUNIKATION` |
| 6 | Minimaler Abstand $d_{\min} < S$ | `OBJEKT_STOPP` (Motor AUS) |
| – | Alle Prüfungen bestanden | `BETRIEB` mit der Sollstufe[cite: 9] |

4. **Freigabe & Takt:** Schreibt `safety_state`, weckt die Motorsteuerung per Condition-Variable und schläft bis zum nächsten absoluten Zeitpunkt (`clock_nanosleep` mit `TIMER_ABSTIME`)[cite: 9].

### 3. Wichtige Entscheidungen und Watchdog-Bedingung

* **Fail-Safe-Grundstellung:** `safety_evaluate()` initialisiert das Ergebnis mit `FEHLER / SENSOR / AUS`. Eine Fahrstufe wird ausschließlich im letzten Pfad eingetragen (SAF-01)[cite: 9].
* **Kein Speichern von Fehlern:** Der Zustand wird in jedem Zyklus neu ermittelt. Sind alle Bedingungen wieder erfüllt, läuft der Motor ohne Quittierung wieder an (SAF-11)[cite: 9]. `SHUTDOWN` hingegen ist ein Endzustand[cite: 9].
* **Quervergleich P3 auf Basis neuer Messwerte:** Jeder Messwert trägt einen Zähler `seq`. P3 wird nur bewertet, wenn beide Werte gültig sind und seit der letzten Bewertung mindestens ein Sensor einen neuen Wert geliefert hat[cite: 9]. Zwei Bewertungen mit $|d_1 - d_2| > 50\,\text{mm}$ hintereinander verletzen P3; eine Bewertung ohne Abweichung setzt den Zähler zurück (siehe [abweichungen.md](abweichungen.md))[cite: 9].
* **Vorläufige Sicherheitsabstände:** In `pi2_config.h` sind vorläufig 30, 50 und 80 cm hinterlegt (SAF-07)[cite: 9]. Beim Start prüft `safety_config_valid()`, dass sie streng monoton wachsen[cite: 9].
* **Grenzwerte & Reaktionszeit:** Die Grenzen (300 ms, 150 ms, 50 mm, $d_{\min} = S$) sind einschließlich[cite: 9]. Bei Kommunikationsverlust beträgt die maximale Reaktionszeit $300\,\text{ms} + 50\,\text{ms} = 350\,\text{ms}$ (SAF-05)[cite: 9].

#### Watchdog-Bedingung (`safety_motor_up_to_date()`)
Vergleicht die zuletzt geschriebene Generation von `safety_state` mit der Rückmeldung in `motor_status`[cite: 9]. Der Watchdog wird nur getriggert, wenn die Motorsteuerung maximal einen Zyklus (50 ms) zurückliegt und nicht „unbekannt“ meldet[cite: 9]:

| Fall | Folge |
|---|---|
| Safety-Logik oder Motorsteuerung hängt | Watchdog wird nicht mehr bedient $\rightarrow$ Hardware-Reset nach 1 s |
| Motor AUS konnte nicht gesetzt werden | Rückmeldung „unbekannt“ $\rightarrow$ Hardware-Reset nach 1 s |
| Prozess stürzt ab (`SIGSEGV`, `kill -9`) | Watchdog läuft weiter $\rightarrow$ Hardware-Reset nach 1 s |
| Watchdog-Trigger schlägt fehl | Safety-Logik fordert sofort kontrolliertes Beenden an[cite: 9] |

### 4. Zykluszeitüberwachung und Nachlaufmessung
* **Jitter-Erfassung:** `safety_thread` erfasst die maximale Startverzögerung (`max_late_us`) und Zyklusüberschreitungen (`overruns`) in `safety_state` (SAF-06)[cite: 9].
* **Nachlaufmessung (`run <1|2|3> <s>`):** Ersetzt in `pi2_app_test` für die gewählte Dauer den Befehl von Pi 1 bei aktiven Sicherheitsprüfungen[cite: 9]. Nach Ablauf folgt `FEHLER / KOMMUNIKATION` und Motor AUS; der exakte Abschaltzeitpunkt wird im Test-Log für die Nachlaufmessung festgehalten (SAF-10)[cite: 9].

---

## Teil B: Sensoren (`sensors.c`)

### 1. Aufgabe und Messablauf (60-ms-Periode)
Zwei unabhängige Sensor-Threads lesen je einen HC-SR04 aus, prüfen den Messwert gegen **P1** und **P2** und schreiben Abstand, Gültigkeit, Zeitstempel und `seq` nach `sensor_data[i]` (SAF-03, SAF-04)[cite: 10]:

1. **Phasenversatz:** Beide Threads starten von einem gemeinsamen Startzeitpunkt (`sensors_set_start_time()`), Sensor 2 liegt exakt 30 ms hinter Sensor 1, damit sich die Ultraschallimpulse nicht gegenseitig stören[cite: 10].
2. **Trigger & Echo-Fenster:** Thread merkt sich die monotone Startzeit `t0`, löst mit `hal_sonar_trigger()` einen 10-µs-Impuls aus und wartet ein festes Messfenster von 25 ms ab (ein Echo aus 400 cm benötigt ca. 23,3 ms)[cite: 10].
3. **Ganzzahlige Umrechnung:** $d\,[\text{mm}] = (t_{\text{Echo}}\,[\mu\text{s}] \cdot 343) / 2000$[cite: 10].
4. **Plausibilisierung & Speichern:** `sensor_check_sample()` prüft P1 und P2; das Ergebnis wird mit `t0` und erhöhtem Zähler `seq` (beginnend bei 1; 0 = noch nie gemessen) gespeichert[cite: 10]. Verpasste Takte werden nicht nachgeholt, sondern von der aktuellen Zeit aus neu aufgesetzt[cite: 10].

### 2. Plausibilitätsprüfungen (P1 & P2)

| Prüfung | Bedingung für „ungültig“ (`valid = false`) |
|---|---|
| **P1 (Messbereich)** | Kein Echo im 25-ms-Fenster, $d < 20\,\text{mm}$ oder $d > 4000\,\text{mm}$ |
| **P2 (Änderungsrate)** | Änderung gegenüber dem Bezugswert $> 2\,\text{mm/ms}$ (ganzzahlig: $|\Delta d| \cdot 1000 > 2 \cdot \Delta t$ mit $\Delta t$ in $\mu\text{s}$)[cite: 10] |

* **Bezugswert für P2:** Referenz ist stets die letzte Messung, die **P1** bestanden hat (auch wenn sie selbst P2 verletzt hat, siehe [abweichungen.md](abweichungen.md))[cite: 10]. Nach einem P1-Fehler oder beim allerersten Messwert entfällt P2 einmalig[cite: 10].
* **Konservatives Datenalter:** Da `t0` den *Beginn* der Messung markiert, ist das berechnete Datenalter (P4) konservativ größer als bei einer Zeitstempelung am Messungsende.
* **Schnell bewegte Objekte:** Bei 60 ms Periode erlaubt P2 maximal 120 mm Abstandsänderung; ein seitlich eintretendes Objekt löst daher zunächst `FEHLER / SENSOR` und im Folgeschritt `OBJEKT_STOPP` aus (Motor ist in beiden Fällen AUS)[cite: 10]. Durch den 30-ms-Versatz weichen $d_1$ und $d_2$ bei schnellen Objektbewegungen um mehrere Zentimeter voneinander ab (bei $2\,\text{m/s}$ um $6\,\text{cm}$) und lösen P3 aus[cite: 10].

### 3. Testmodus (`pi2_app_test`)
Nur im Test-Build (`SSM_TESTMODE`) stehen über `stdin` folgende Fehlereinspeisungen zur Verfügung[cite: 10]:

| Befehl | Wirkung | Testfall |
|---|---|---|
| `force <1\|2> <mm>` | Überschreibt den Rohmesswert eines Sensors | TC-01a, TC-01b, TC-02 |
| `unforce <1\|2>` | Hebt die Vorgabe wieder auf | – |
| `block <1\|2> <ms>` | Hält den Sensor-Thread einmalig an (provoziert P4) | TC-04 |
| `d <1\|2> <mm>` | Setzt den simulierten Abstand (`0` = kein Echo) | TC-05[cite: 10] |
