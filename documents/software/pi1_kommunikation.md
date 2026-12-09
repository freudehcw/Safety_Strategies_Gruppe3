# Pi 1 – Kommunikation (`bt_client.c` und `common/`)

Erstellt mit Unterstützung eines Sprachmodells (Claude Code, Claude Opus 5.5), geprüft von: <Name>

## 1. Aufgabe

Der Kommunikations-Thread `comm` (`bt_client.c`) baut die Verbindung zu Pi 2 auf, übernimmt die Session, sendet alle 100 ms einen `HEARTBEAT` mit der gewählten Stufe und wertet jeden `STATUS` von Pi 2 aus. Beim Beenden sendet er `STOP` und wartet auf `ACK`. Er ist der einzige Thread, der Kryptografie und Socket benutzt.

Die verwendeten Bausteine aus `src/common/`:

| Datei | Rolle |
|---|---|
| `transport.c` | Socket für Bluetooth RFCOMM (Kanal 1, `BT_SECURITY_HIGH`) oder TCP; nicht blockierender Verbindungsaufbau |
| `proto_stream.c` | Zerlegt den Byte-Strom in Frames; prüft Typ und Länge **vor** der Entschlüsselung |
| `protocol.c` | Frame kodieren/dekodieren: 11 Byte AAD (Typ, Länge, Session-ID, Sequenznummer), 12 Byte Nonce, Nutzdaten, 16 Byte GCM-Tag |
| `crypto_utils.c` | Schlüssel laden (32 Byte, Datei höchstens `0600`), AES-256-GCM über OpenSSL EVP, zufällige Nonce je Frame (`getrandom`) |
| `session.c` | Session-ID und streng steigende Sequenznummern |

## 2. Ablauf (Phasen in `bt_client.c`)

| Phase | Was passiert | Übergang |
|---|---|---|
| `DISCONNECTED` | wartet bis zum nächsten Versuch (1 s nach dem letzten Versuch bzw. Verlust) | Versuch starten → `CONNECTING` |
| `CONNECTING` | nicht blockierendes `connect()`, Abschluss über `poll()` | verbunden → `WAIT_STATUS`; Fehler oder 5 s → `DISCONNECTED` |
| `WAIT_STATUS` | wartet auf den ersten gültigen `STATUS` und übernimmt daraus Session-ID und Sequenznummer | gültig → `ONLINE`; nach 1 s ohne → `DISCONNECTED` |
| `ONLINE` | `HEARTBEAT` alle 100 ms, sobald eine Stufe gewählt ist; jeder `STATUS` aktualisiert `link_status` | Socket-Fehler → `DISCONNECTED`; Programmende → `STOPPING` |
| `STOPPING` | `STOP` senden, höchstens 2 s auf `ACK` warten | `ACK` oder Zeitablauf → `DONE` |

Jede empfangene Nachricht wird in fester Reihenfolge geprüft (SEC-02): **Typ und Länge** (`proto_stream`, Fehler → Verbindungsabbau, weil der Strom nicht mehr synchron ist) → **GCM-Tag** (`proto_decode`) → **Session-ID und Sequenznummer** (`session_check_rx`) → **Wertebereich** (`proto_status_unpack`). Erst danach werden Inhalte verwendet. Jeder Fehlschlag wird verworfen und protokolliert (TC-08, TC-09).

## 3. Wichtige Entscheidungen

* **Pi 2 vergibt die Session:** Pi 1 übernimmt Session-ID und Sequenznummer aus dem ersten gültigen `STATUS`. Pi 1 braucht dafür keinen eigenen Handshake. Ein eingespieltes altes `STATUS` führt nur dazu, dass Pi 2 die Heartbeats verwirft und im sicheren Zustand bleibt.
* **Kein Überlauf der Sequenznummer:** Ist `UINT32_MAX` vergeben, wird die Verbindung abgebaut; nach dem Neuaufbau gibt es eine neue Session.
* **Absolute Zeitpunkte:** Heartbeats werden mit `CLOCK_MONOTONIC` und `TIMER_ABSTIME` geplant, Verzögerungen summieren sich nicht auf.
* **Heartbeat erst nach Stufenwahl:** Ohne gewählte Stufe sendet Pi 1 nichts; Pi 2 lässt den Motor deshalb aus.
* **Fehlerdiagnose:** Fehlgeschlagene Verbindungsversuche werden mit `errno` protokolliert (nur der erste einer Serie und jeder Wechsel). Scheitern alle Tags der ersten Nachrichten, weist Pi 1 auf unterschiedliche Schlüssel hin.

## 4. Leicht übersehene Stellen

* Bluetooth liefert einen **Datenstrom**, keine Pakete: Ein Frame kann in mehreren `recv()`-Aufrufen ankommen, oder mehrere Frames in einem.
* Der GCM-Tag schützt auch die unverschlüsselten Kopffelder (AAD). Eine geänderte Sequenznummer fällt deshalb schon bei der Tag-Prüfung auf.
* `crypto_seal`/`crypto_open` sind nicht threadsicher (wiederverwendete OpenSSL-Kontexte). Nur `comm` darf sie aufrufen.
* `BT_SECURITY_HIGH` verlangt eine Kopplung mit Zahlencode-Bestätigung; eine alte Kopplung ohne Bestätigung führt zu `Permission denied`.

## 5. Mögliche Prüfungsfragen

1. **Warum werden Typ und Länge vor dem GCM-Tag geprüft, obwohl sie noch nicht authentisiert sind?**
   Ohne Länge weiß der Empfänger nicht, wo der Frame endet, und kann den Tag gar nicht prüfen. Unbekannter Typ oder falsche Länge bedeutet, dass der Datenstrom nicht mehr synchron ist. Dann wird die Verbindung abgebaut statt weiterzulesen. Verwendet werden die Felder erst nach der Tag-Prüfung.

2. **Wie verhindert das Protokoll das Wiedereinspielen aufgezeichneter Nachrichten (Replay)?**
   Jede Nachricht trägt Session-ID und Sequenznummer im authentisierten Kopf. Der Empfänger akzeptiert nur die aktuelle Session-ID und nur Sequenznummern größer als die zuletzt akzeptierte. Pi 2 erzeugt bei jeder Verbindung eine neue zufällige Session-ID, alte Nachrichten passen daher nicht mehr.

3. **Was passiert, wenn Pi 1 abstürzt oder die Funkverbindung abreißt?**
   Pi 2 erhält keinen gültigen `HEARTBEAT` mehr und setzt nach 300 ms einen Kommunikationsfehler; spätestens 350 ms nach der letzten gültigen Nachricht ist der Motor aus (SAF-05). Die Sicherheit hängt nicht von Pi 1 ab. Pi 1 zeigt nach 300 ms ohne `STATUS` „Verbindung getrennt“ und versucht jede Sekunde neu zu verbinden.

4. **Warum wird für jeden Frame eine neue zufällige Nonce erzeugt, und warum steht sie im Klartext im Frame?**
   Bei AES-GCM darf eine Nonce mit demselben Schlüssel nie wiederholt werden, sonst sind Vertraulichkeit und Integrität gebrochen. Der Schlüssel ist statisch, deshalb kommt die Nonce je Frame aus `getrandom`. Geheim muss sie nicht sein; der Empfänger braucht sie zum Entschlüsseln.

5. **Wozu dient `BT_SECURITY_HIGH`, wenn die Nachrichten ohnehin mit AES-256-GCM geschützt sind?**
   Als zusätzliche Schicht: Nur ein mit Zahlencode-Bestätigung gekoppeltes Gerät kann überhaupt eine Verbindung aufbauen und Bytes einschleusen. Damit kann kein fremdes Gerät den einzigen Verbindungsplatz von Pi 2 belegen (Verfügbarkeit). Die maßgebliche Absicherung bleibt AES-256-GCM auf Anwendungsebene (SEC-01).
