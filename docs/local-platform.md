# Lokale Plattform

## Start

Im Repository mit Python 3.10 oder neuer starten.

```bash
python3 src/server.py
```

Dashboard unter <http://localhost:8765> öffnen. Der Server verwendet ausschließlich die Python-Standardbibliothek. Für USB im Browser Chrome oder Edge verwenden. Die [Web Serial API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API) benötigt einen unterstützten Browser und einen sicheren Kontext, etwa localhost.

SQLite speichert den Arbeitsstand unter `.local/workspace.sqlite3`. Dieser Ordner ist von Git ausgeschlossen. Beim Neustart bleiben Empfangsereignisse und Aufgaben erhalten. Ein anderes Protokoll kann mit `--db /pfad/zum/lauf.sqlite3` gewählt werden.

## ESP32 anschließen

1. Empfangs-ESP32 per USB am Laptop anschließen.
2. Die tatsächliche Baudrate aus der Firmware eintragen. Der Vorschlag im Formular ist 115200 und muss mit der Firmware übereinstimmen.
3. „USB verbinden“ wählen und den Port freigeben.
4. Unter „Empfangsprotokoll“ die eingehenden Zeilen prüfen.

Jede Zeile wird als JSON gemäß [Übergabeformat](hardware-software-handoff.md) gelesen oder als Rohzeile gespeichert. Abgelehnte strukturierte Meldungen werden als Rohzeile mit Parserhinweis gespeichert. Verfügbare Herkunftsangaben müssen gemeinsam mit dem Firmware-Verantwortlichen zugeordnet werden.

Der Empfang läuft, solange der angeschlossene Browser geöffnet bleibt. Ein weiterer serieller Monitor kann denselben Port blockieren. Die USB-Verbindung zur tatsächlichen Hardware ist noch zu prüfen.

## Datenfluss

```text
Empfangs-ESP32 → USB-Serial → Browser → lokale HTTP-API → SQLite
                                             ↓
                                   Stations- und Sensoransicht
                                   Empfangshistorie und Export
                                   gemeldete Verbindungen
```

Der lokale Dienst bindet an `127.0.0.1`. Die API ist damit für Prozesse auf diesem Laptop erreichbar. Ein ESP32 kann diese Adresse über WLAN nicht erreichen. Für einen späteren WLAN-Anschluss sind Netzwerkbindung, Zugriffsschutz und die konkrete ESP32-HTTP-Ausgabe noch zu implementieren.

## API

| Methode und Pfad | Verhalten |
|---|---|
| `GET /api/state` | Letzte 2.000 Empfangsereignisse und aktuelle Aufgaben/Entscheidungen |
| `POST /api/events` | Ein Ereignis nach dem dokumentierten Übergabeformat speichern |
| `GET /api/export` | Gesamtes Empfangsprotokoll und Arbeitsstand als JSON |
| `POST /api/work` | Aufgabe oder Entscheidung anlegen oder mit Versionsprüfung aktualisieren |
| `GET /api/wind` | Modellierte Driftspur aus Höhenwind (`lat`, `lon`, `mode`, `float_level`, `hours`, optional `profile`) |
| `POST /api/flight-plan` | Release-Zeitpunkte zu einem Zielpunkt (`targetLat`, `targetLon`, optional `hours`, `mode`, `floatLevel`, `windError`, `directionErrorDeg`, `profile`) |

POST-Anfragen verwenden `Content-Type: application/json` und maximal 64 KiB. Schemafehler liefern HTTP 400, konkurrierende Bearbeitung HTTP 409, eine nicht erreichbare Vorhersage HTTP 502. Browseranfragen müssen vom selben lokalen Ursprung stammen. Der Prototyp ist für die lokale Verwendung ausgelegt.

## Winddrift (Modellausgabe)

`GET /api/wind` und `POST /api/flight-plan` nutzen [`src/wind.py`](../src/wind.py). Ohne `profile`-Parameter wird eine Live-Höhenwindvorhersage von Open-Meteo geladen. Mit `profile=<datei>.json` wird ein aufgezeichnetes Profil aus `data/` verwendet, damit die Endpunkte auch ohne Internet funktionieren.

Die Antwort enthält immer `provenance` (Anbieter, Modell, Abrufzeit) und bei der Planung den Hinweis, dass die Empfindlichkeitsbreite aus einer **angenommenen** Windunsicherheit stammt. Das Ergebnis ist eine modellierte Position, keine Messung und keine Zusage. Die einzige Netzabfrage des Dienstes ist diese Vorhersage; die Karte und der übrige Betrieb bleiben offline.

Ein Arbeitseintrag enthält `kind` (`task` oder `decision`), `title`, `owner`, `status` (`open`, `active`, `done`) und `notes`. Bei Änderungen werden die vom Server gelieferten Felder `id` und `version` mitgesendet. Ein Versionskonflikt erfordert erneutes Laden und Abgleichen.

## Bedeutung der Anzeige

- `LAST HEARD` entspricht dem letzten erfassten Ereignis einer bekannten Quelle. Ausbleibender Empfang sagt allein nichts über ihre Stromversorgung aus.
- Die Frischegrenze wird im Dashboard eingestellt. `FRESH` und `STALE` beziehen sich auf eine angegebene Entstehungszeit mit bekannter UTC-Zeitbasis. Fehlt sie, bleibt das Quelldatenalter unbekannt.
- Die Kombination aus Quelle, Neustartkennung und ursprünglicher Nachrichtenkennung ermöglicht Duplikaterkennung. Ohne vollständige Kennung bleibt sie eingeschränkt. Alle Empfangsereignisse bleiben im Protokoll.
- Eine ältere, erstmals empfangene Meldung mit bekannter Entstehungszeit überschreibt keinen jüngeren Datensatz mit bekannter Entstehungszeit.
- Die Topologie zeigt gemeldete Pfadabschnitte und ihre Ereignisnummern. Das Diagramm verwendet eine grafische Anordnung. Geografische Positionen sind noch nicht implementiert.
- Exportdateien können im Browser als `REPLAY` geöffnet werden. Der Zeitregler verwendet die ursprünglichen Empfangszeiten. Replay-Daten werden im Browser gehalten. Die Aufgabenansicht bleibt der aktuelle lokale Arbeitsstand.

## Nächste Softwarearbeit nach der Hardware-Übergabe

- [ ] Tatsächliche Ausgabe an das Übergabeformat anbinden und mit echtem Mitschnitt prüfen.
- [ ] Quelle, Neustartkennung und Nachrichtenkennung gemeinsam bestätigen.
- [ ] Eine echte Sensoransicht anhand vorhandener Geräte verifizieren.
- [ ] Empfangspause, verspätete Daten und USB-Trennung am tatsächlichen Aufbau prüfen.
- [ ] Falls WLAN gebraucht wird, einen authentifizierten Anschluss mit definiertem Netzwerkzugriff ergänzen.
- [ ] Positions- und Umweltinformationen mit Herkunft und Unsicherheit spezifizieren, sobald ihr Informationsnutzen geklärt ist.
- [ ] Bei größerem Ereignisvolumen serverseitige Stationszustände und paginierte Historie ergänzen. Die aktuelle Ansicht ist auf 2.000 Ereignisse begrenzt, der Export lädt alle Ereignisse in den Speicher.

## Prüfung

```bash
python3 -m unittest discover -s src -p 'test_*.py' -v
```

Die Regressionstests nutzen eine temporäre Datenbank und künstliche Eingaben. Sie prüfen Duplikate bei gleichzeitiger Annahme, Neustarts, ungültige Eingaben, Persistenz, Export und Versionskonflikte. `src/test_wind.py` prüft zusätzlich das Driftmodell offline gegen das aufgezeichnete Profil und einen synthetischen Windsäulen-Fall. Der reale Funk-/USB-Anschluss braucht einen eigenen Anschlussversuch.

### Verifikation dieses Arbeitsstands

Fünf automatisierte Python-Regressionstests bestanden. Zusätzlich wurden fünf JavaScript-Prüfungen mit nachgebildeten DOM-/Canvas-Schnittstellen ausgeführt. Sie prüfen verspätete Daten, Heartbeats bei veralteten Quelldaten, unbekannte Entstehungszeit, die Replay-Zeitbasis und HTML-Escaping. JavaScript-Syntax und die HTTP-Auslieferung von HTML, CSS, JavaScript und Zustands-API wurden geprüft.

Die visuelle Browserprüfung war wegen fehlendem Browserzugriff blockiert. Ein echter ESP32-/USB-Anschluss wurde in dieser Sitzung noch nicht verifiziert.
