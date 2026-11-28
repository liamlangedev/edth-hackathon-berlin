# Lokale Plattform

## Start

Im Repository mit Python 3.10 oder neuer starten. Es wird ausschließlich die Python-Standardbibliothek verwendet.

```bash
python3 src/server.py            # Windows: python src/server.py
```

Dashboard unter <http://localhost:8765> öffnen. Für USB im Browser Chrome oder Edge verwenden ([Web Serial API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API), sicherer Kontext localhost).

SQLite speichert den Arbeitsstand unter `.local/workspace.sqlite3` (von Git ausgeschlossen). Ein anderes Protokoll wählt `--db /pfad/zum/lauf.sqlite3`, einen anderen Port `--port`.

### Migration bestehender Daten

Beim ersten Start mit einer Datenbank im alten Schema 1 passiert Folgendes:

1. Eine vollständige Sicherung `workspace.backup-schema1-<Zeitstempel>.sqlite3` wird neben der Datenbank angelegt. Der Startbefehl gibt ihren Pfad aus.
2. Alle Schemaänderungen und Zuordnungen laufen in **einer** Transaktion. Ein abgebrochener Start hinterlässt das unveränderte Schema 1. Der nächste Start migriert erneut (Test `test_interrupted_migration_leaves_schema1_intact`).
3. Bisherige Ereignisse kommen in einen Lauf „Historische Aufzeichnung (vor Schema 2)“ mit Modus `historical`. Ereignis-IDs, Rohdaten und Aufgaben bleiben unverändert. Adapter, Sitzungen und Herkunft bleiben ausdrücklich unbekannt (`origin: legacy`, Erfassungsabdeckung „unbekannt“).
4. Frühere Duplikatmarkierungen bleiben erhalten. Gleiche Kennung mit abweichendem Inhalt wird zusätzlich als `conflict` markiert.
5. Ein weiterer Start ändert nichts (Schemaversion in `schema_meta`).

## Begriffe

| Begriff | Bedeutung in der Software |
|---|---|
| **Lauf** | Versuch mit Name, Zweck, Modus (`live`, `test`, `historical`, `archive`), Start/Ende und versionierter Konfiguration. Genau ein laufender `live`/`test`-Lauf ist aktiv und nimmt Ereignisse ohne `runId` an. Fehlt einer, entsteht beim ersten Ereignis „Ad-hoc-Lauf ohne Sollbestand“. |
| **Konfiguration / Sollbestand** | Erwartete Stationen mit Rolle, Zuständigkeit, Messkanälen, Altersgrenzen; Ortsanforderung, Abnahmezeitpunkt, Aufwand, Rollen. Jede Änderung ist eine neue Fassung mit Autor, Grund und Zeitpunkt. Eine Auswertung verwendet die zum Betrachtungszeitpunkt gültige Fassung. |
| **Erfassungssitzung** | Ein Adapter (z. B. USB-Empfänger) zeichnet in einen Lauf auf. Beginn, Lebenszeichen, letzter gespeicherter Eingang und Ende mit Grund. Pro Adapter ist gleichzeitig nur eine lebende Sitzung erlaubt (HTTP 409). Sitzungen ohne Lebenszeichen enden nach 15 s, beim Dienstneustart offene Sitzungen enden mit dem letzten Lebensnachweis. |
| **Erfassungslücke** | Zeit innerhalb des Laufs, die keine Sitzung abdeckt. Sie wird aus den Sitzungen abgeleitet. Eine offene Sitzung gilt bis 10 s nach ihrem letzten Lebenszeichen als abgedeckt. Ohne Sitzungsdaten ist die Abdeckung „unbekannt“. |
| **Empfangsvorgang** | Ein gespeichertes Ereignis mit serverseitiger ID (Reihenfolge), optionaler stabiler `captureId`, Sitzung, Empfangszeit (`receivedAt`, vom Browser beim Lesen der Zeile), Speicherzeit (`storedAt`), Quellzeit (`sourceTime`) und deren Qualität. |
| **Quellenidentität** | `nodeId` + `bootId` + `messageId`, gültig **innerhalb eines Laufs**. Gleiche Identität und gleicher Inhalt: `duplicate` (verjüngt die Quelle nicht). Gleiche Identität, anderer Inhalt: `conflict` (bleibt sichtbar, Hinweis `identity-conflict`). Fehlt ein Teil, ist die Duplikaterkennung nicht verfügbar (`dedupeAvailable: false`). |
| **Stationskennung** | Rohkennung bleibt im Ereignis. Die fachliche Kennung entfernt nur führende/abschließende Leerzeichen. Mehrere Schreibweisen derselben fachlichen Kennung erzeugen den Hinweis `identity-conflict` (`<id>:spelling`), bevor jemand sie zusammenführt. |
| **Messkanal** | `Modul/Kanal` (Schema 1: `-/name`). Pro Kanal getrennt: letzter empfangener Wert (`lastReceived`) und letzter verlässlich datierter Wert (`lastDated`). Ein verspäteter älterer Wert verdrängt keinen jüngeren datierten Wert. Teilmeldungen aktualisieren nur ihre Kanäle. Heartbeats und leere Telemetrie erzeugen keine Messung. |
| **Frische** | `fresh` / `stale` nach der Altersgrenze des Kanals (sonst Laufvorgabe; 15 s ist als **Arbeitsannahme** gekennzeichnet), `time-unknown` ohne verwertbare Quellzeit, `missing` ohne Wert. |
| **Hinweis** | Deterministische Regel (`rules-1`) mit Gegenstand, Auslöser, Grenzwert, Belegen (Ereignis-IDs), offener Information und Prüfschritt. Pro Lauf, Regel und Gegenstand gebündelt. Verlauf: geöffnet → neuer Beleg → durch neue Daten behoben → erneut aufgetreten. Bestätigungen durch Personen werden getrennt protokolliert und schließen keinen Hinweis. |
| **Ergebnis** | Je erwarteter Station Kriterien mit `met` / `not_met` / `unknown`, Begründung und Beleg. Station: `not_met`, wenn ein Kriterium nicht erfüllt ist, sonst `unknown`, wenn eines unbekannt ist, sonst `met`. Gesamt: Zähler und Nenner gegen den Sollbestand, unerwartete Quellen getrennt. |

### Zeitregeln

- `generatedAt` braucht eine Zeitzone. Kompakte ISO-Formen (`20260101T120000+00:00`) werden serverseitig in `sourceTime` (Epoch-Sekunden) normalisiert; die Oberfläche verwendet nur `sourceTime`.
- Quellzeit bis 1 s nach Empfang: `reported`. 1–5 s: `ahead` (angenommen, Alter auf 0 s begrenzt, Hinweis `source-time-doubtful`). Mehr als 5 s in der Zukunft: `implausible-future`. Vor 2020: `implausible-past` (typisch Uptime statt UTC). Beide gelten als unbekannte Zeit.
- Empfangsreihenfolge ist die persistierte ID. Eine springende Hostuhr ändert sie nicht.
- Jede Auswertung hat einen ausdrücklichen Betrachtungszeitpunkt `at`. Position und Konfiguration gelten so, wie sie zu diesem Zeitpunkt **erfasst** waren. Ein späteres Positionsupdate verändert keinen früheren Rückblick.

### Erfolgsregeln je Kanal

| Lage im Zeitfenster `[at − maxAge, at]` | Ergebnis |
|---|---|
| Datierter, frischer Wert mit Status `ok` und passender Einheit | `met` |
| Frischer Wert, aber Einheit weicht ab oder fehlt ohne Beschreibung | `unknown` |
| Aktuelle Messung ohne verwertbare Quellzeit | `unknown` |
| Station meldet Status `error`/`disconnected`/`unknown` | `not_met` |
| Station im Fenster gehört, Kanal fehlt oder ist alt | `not_met` |
| Station im Fenster nicht gehört und Erfassung im Fenster nicht belegt (Lücke oder Abdeckung unbekannt) | `unknown` (keine sichere Entwarnung) |
| Station im Fenster nicht gehört, Erfassung belegt | `not_met` |

Ortsanforderung: keine/alte Position oder zu ungenau → `not_met`; Genauigkeit unbekannt bei geforderter Genauigkeit → `unknown`.

## Datenvertrag (Ereignis)

`schemaVersion: 1` wird unverändert angenommen. `schemaVersion: 2` ergänzt:

- `kind: "capabilities"` mit `profileVersion`, optional `firmware`, `modules[]` → `{module, type, channels[] → {channel, valueType, unit|null, meaning}}`. Ein Dateiimport derselben Beschreibung setzt `origin: "import"` und ergibt denselben fachlichen Zustand.
- Messwerte `{module, channel, valueType: numeric|raw|boolean, value, unit, status: ok|error|disconnected|unknown}`. `numeric` braucht eine Einheit, `raw` erfindet keine, `boolean` hat keine. Bei Status ≠ `ok` ist `value` leer. Ein gültiger Nullwert bleibt ein Wert.
- `position {lat, lon, accuracyM}` als gemeldete Positionsbeobachtung.

Erfassungshülle (beide Versionen, wird nicht Teil des Quellereignisses): `captureId`, `sessionId`, `runId`, `hostReceivedAt`. Gleiche `captureId` mit gleichem Inhalt liefert den bisherigen Empfangsvorgang (`replayed: true`, HTTP 200). Mit anderem Inhalt kommt HTTP 409.

### Dokumentierte CC1101-Ausgabe

Die Oberfläche erkennt die Empfängerzeile aus [hardware/cc1101-433mhz bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) direkt:

```text
Got from node 1  #64  value=67  RSSI=-67.50 dBm  LQI=14   received=50 lost=0 crcErr=0
```

| Ausgabe | Gespeichert als |
|---|---|
| `node 1` | `nodeId: "cc1101:1"`. Die 8-Bit-Kennung gilt nur in diesem Funkprotokoll, deshalb mit Namensraum |
| `#64` | `messageId: "64"` (Zähler auf dem Draht). Eine `bootId` gibt es nicht, daher ist die Duplikaterkennung nicht verfügbar |
| `value=67` | Kanal `sender/uptime` in `s` (laut Sketch Sekunden seit Start, 16 Bit) |
| `RSSI`, `LQI` | Kanäle `rx-link/rssi` (`dBm`) und `rx-link/lqi` (Rohwert) |
| `received/lost/crcErr` | `receiverStats` (Zähler des Empfängers, keine Quellenmessung) |
| Zeit | `generatedAt: null`. Uptime ist keine UTC-Zeit, das Datenalter bleibt unbekannt |
| `Packet damaged (CRC error)`, `… failed, code N` | Rohzeile mit erklärendem Parserhinweis |

### Basisstation aus PR #5 (`9b9979b`)

Auch `REQUEST from node 2  sound #… value=… RSSI=… dBm LQI=… total=…` wird über USB erfasst. Die Zeile beschreibt den Eingang an der Basis, nicht die Identität der ursprünglichen Messquelle. `value` ist weitergereichte Uptime, kein Schallpegel. Quellzeit und vollständiger Pfad bleiben unbekannt. [Basisstation und Mitschnitt](basisstation-fusion.md).

Jede USB-Zeile wird zuerst an Zeilengrenzen geteilt. Die Längengrenze (32.768 Zeichen) gilt pro Zeile. Eine zu lange Zeile wird mit Anfang und Länge als Rohzeile gespeichert, ein am Ende abgebrochener Datensatz als „unvollständig“. Speicherfehler (HTTP 5xx, Zeitüberschreitung) werden mit derselben `captureId` wiederholt. Nur eine inhaltlich abgelehnte Struktur (HTTP 400) wird zusätzlich als Rohzeile `<captureId>:raw` gesichert. Nicht speicherbare Ereignisse bleiben mit Identität in der Oberfläche und lassen sich erneut senden.

## Datenfluss

```text
Empfangs-ESP32 → USB-Serial → Browser (capture.js: Zeilen, Parser, Erfassungs-ID, Wiederholung)
                                   ↓  POST /api/events (Sitzung, captureId)
                              lokale HTTP-API → SQLite (Ereignishistorie = Quelle der Wahrheit)
                                   ↓
                     domain.evaluate(Lauf, Fassung, Ereignisse, Sitzungen, Positionen, at)
                                   ↓
     Stationen · Kanäle · Hinweise · Ergebnis · Karte · Journal · Export · Übergabe
```

Winddrift (`src/wind.py`) läuft getrennt. Ergebnisse werden als eigene Drift-Artefakte gespeichert und verändern keinen gemessenen Zustand.

Der Dienst bindet an `127.0.0.1` und prüft Host/Origin (nur gleicher lokaler Ursprung). Ein ESP32 kann ihn über WLAN nicht erreichen. Ein WLAN-Anschluss braucht Netzwerkbindung, Authentifizierung und Schutz der Daten. Das ist nicht umgesetzt.

## API

POST verwendet `Content-Type: application/json`. Grenzen: 64 KiB, Läufe/Konfiguration 4 MiB, Import 512 MiB. Statuscodes: 400 Schema/Eingabe, 403 fremder Ursprung, 404 unbekannt, 409 Konflikt (Version, `captureId`, Adapter belegt, schreibgeschützter Lauf), 413 zu groß, 415 falscher Inhaltstyp, 502 Vorhersage nicht erreichbar, 503 Datenbank nicht verfügbar (Ereignis **nicht** bestätigt).

| Methode und Pfad | Verhalten |
|---|---|
| `GET /api/state` | Unverändert: letzte 2.000 Ereignisse (alle Läufe) und Aufgaben |
| `GET /api/export` | Unverändert: Schema-1-Gesamtexport |
| `POST /api/events` | Ereignis speichern. Optional `runId`, `sessionId`, `captureId`, `hostReceivedAt`. 201 neu, 200 Wiederholung |
| `GET /api/events/<id>` | Ein Ereignis direkt, unabhängig vom Journalfenster |
| `GET /api/runs` · `POST /api/runs` | Läufe auflisten / anlegen (`name`, `purpose`, `mode` live/test, `config`, `author`); neuer Lauf wird aktiv |
| `GET /api/runs/<id>` | Lauf und alle Konfigurationsfassungen |
| `POST /api/runs/<id>/config` | Neue Fassung (`config`, `reason`, `author`, `baseVersion`); 409 bei veralteter Basis |
| `POST /api/runs/<id>/end` · `/activate` | Lauf beenden (schließt Sitzungen) / aktiv setzen |
| `GET /api/runs/<id>/summary?at=` | Gesamtzustand zum Zeitpunkt `at` (Epoch oder ISO, Standard jetzt). Nur bei „jetzt“ wird der Hinweisverlauf fortgeschrieben |
| `GET /api/runs/<id>/journal?before=&limit=&q=&station=&kind=` | Rohereignisse neueste zuerst, stabiler Cursor `before` |
| `GET /api/runs/<id>/positions` · `POST /api/positions` | Positionsbeobachtungen (`station`, `lat`/`lon` oder `area`, `source` manual/survey/reported/external-estimate, `accuracyM`, `observedAt`, `note`) |
| `GET /api/runs/<id>/map.geojson[?at=]` | Schreibgeschützter Kartenstand eines Testlaufs; GeoJSON mit Punkten und gemeldeten Verbindungen. `at` wie bei `summary`. Live- und Archivläufe erhalten `403`. |
| `GET /api/runs/<id>/hints` · `POST /api/hints/<id>/ack` | Hinweisverlauf / Bestätigung (`by`, `note`) |
| `POST /api/sessions` · `/api/sessions/<id>/alive` · `/end` | Erfassungssitzung beginnen (`adapter`, `baud`, `runId`), Lebenszeichen, Ende (`reason`) |
| `GET /api/runs/<id>/export[?work=1]` | Gestreamter Export aus einem Datenbank-Lesestand (`snapshot.maxEventId`). Aufgaben/Teamnotizen nur mit `work=1` |
| `POST /api/import` | Export (Schema 2 oder alter Schema-1-Export) vollständig prüfen, dann als schreibgeschützten Lauf `archive` anlegen. Bei jedem Fehler wird nichts importiert |
| `GET /api/runs/<id>/handover[?format=markdown]` | Übergabebericht |
| `GET /api/work[?run=]` · `POST /api/work` · `GET /api/work/<id>/history` | Aufgaben/Entscheidungen mit Versionsprüfung; optional `runId`, `station`, `evidence`, `nextStep`, `recheck`, `reason`; Historie aller früheren Fassungen |
| `POST /api/measurements` · `GET /api/measurements?limit=` | Synthetischen Messlauf als Artefakt ablegen (nur `kind: "loadtest"`, Zähler, Fristquote 0–100 %, 1–200 Läufe) und die letzten Artefakte abrufen. `GET /api/state` liefert zusätzlich nur `id`, `createdAt`, `kind`, `label` der neuesten Messung |
| `GET /api/wind` · `POST /api/flight-plan` | Unverändert (siehe unten) |
| `POST /api/drift-runs` · `GET /api/drift-runs` | Driftspur und optional Release-Kandidaten berechnen und als Artefakt speichern; bei fehlendem Netz Rückfall auf `data/wind-forecast-sample.json` mit `fallback`-Angabe |
| `GET /api/profiles` | Aufgezeichnete Windprofile in `data/` |
| `GET /api/map` · `GET /map/<bild>` | Offline-Kartenhintergrund laut `data/map/map.json` oder ausdrücklicher Fehlerzustand |

### Kartenstand eines Testlaufs exportieren

Unter **Karte → Testkarte als GeoJSON speichern** den angezeigten Stand herunterladen. Beim Wechsel des Betrachtungszeitpunkts wartet der Button auf den passenden Kartenstand. Der Server wertet denselben Betrachtungszeitpunkt wie in der Karte erneut aus. Nachträglich eingegangene Aufzeichnungen können diese Auswertung ändern. Der Export schreibt keine Hinweise und benötigt keinen Netzwerkdienst außerhalb des Laptops.

Enthalten sind Stationspunkte (`[Länge, Breite]`) mit Herkunft, Genauigkeit und Beobachtungszeit sowie gemeldete Verbindungslinien, sofern beide Endpunkte enthalten sind. Extern geschätzte Positionen, Modellspuren, Rohereignisse, Namen und Notizen werden nicht exportiert. Stationskennungen werden pro Datei durch Aliase ersetzt. **Die Koordinaten bleiben unverändert und sind nicht anonymisiert.** Die Linien belegen keine Funkabdeckung oder aktuelle Erreichbarkeit. Der GeoJSON-Export ist kein Lauf-Backup und wird nicht über „Log öffnen“ importiert.

### Offline-Kartenhintergrund

Ohne `data/map/map.json` zeigt die Karte ein Koordinatengitter und den Hinweis „Kartenhintergrund fehlt“. Für einen vereinbarten zivilen Ausschnitt ein georeferenziertes Bild ablegen:

```json
{"image": "ausschnitt.png", "bounds": {"south": 52.50, "west": 13.36, "north": 52.53, "east": 13.42},
 "source": "z. B. OpenStreetMap-Export für diesen Ausschnitt", "license": "ODbL 1.0, © OpenStreetMap-Mitwirkende",
 "attribution": "© OpenStreetMap-Mitwirkende", "retrievedAt": "2026-11-28"}
```

Quelle und Lizenz sind Pflichtfelder und erscheinen auf der Karte. Massenabruf von Kacheln öffentlicher Server verstößt gegen deren Nutzungsregeln. Den Ausschnitt einmalig exportieren. Ein Hintergrund liegt im Repository noch nicht vor: Der Ausschnitt muss erst vereinbart werden.

## Winddrift (Modellausgabe)

`GET /api/wind`, `POST /api/flight-plan` und `POST /api/drift-runs` nutzen [`src/wind.py`](../src/wind.py). Ohne `profile` wird eine Live-Höhenwindvorhersage von Open-Meteo geladen; mit `profile=<datei>.json` ein aufgezeichnetes Profil aus `data/`. Antworten tragen immer `provenance` (Anbieter, Modell, Abrufzeit) und das Kennzeichen `MODELLED — NOT A MEASUREMENT`. Die Empfindlichkeitsbreite stammt aus einer **angenommenen** Windunsicherheit. Liegt der Startpunkt mehr als 50 km vom Profilort entfernt, enthält die Antwort eine Warnung. CLI, API und Oberfläche liefern für dasselbe Profil dieselbe Spur (Test `test_same_track_in_cli_api_and_drift_artifact`). Der Vergleich mit einer real verfolgten Flugbahn steht aus. Bis dahin ist die Genauigkeit ungeprüft.

## Prüfung

```bash
python -m unittest discover -s src -p "test_*.py" -v   # Backend, Abnahmefälle Phasen 1–7
node --test src/test_capture.cjs                         # USB-Zeilen, Parser, Zustellung
python src/loadtest.py --stations 100 --rate 50 --duration 60 --report docs/nachweise/lasttest.md
```

Alle Tests verwenden temporäre Datenbanken und künstliche Eingaben. Sie belegen Softwareverhalten, keine Hardware. Der Nachweisstand je Phase steht in [nachweisstand.md](nachweisstand.md).
