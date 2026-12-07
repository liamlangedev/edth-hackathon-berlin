# Vergleich und Tageslauf (Phase 8)

Protokolle für die Entscheidung „weiter ausbauen“, „auf die nachgewiesene Integrationslücke begrenzen“ oder „Annahme verwerfen“. Was nur mit Testpersonen, echter Hardware oder Fremdsoftware geht, ist als **offen** gekennzeichnet und wird nicht durch Softwaretests ersetzt.

## Stand je Aufgabe

| Aufgabe | Stand | Nachweis |
|---|---|---|
| Diagnose mit sortierter Liste vs. Karte/Hinweisen | **offen**: Protokoll und Szenarien unten fertig, keine Testpersonen | – |
| Vorhandene Software (Meshtastic / MeshMonitor) auf dieselbe Aufgabe | **Schreibtischprüfung erledigt, praktischer Versuch nicht möglich** (siehe unten) | Herstellerdokumentation |
| Softwarelast mit eindeutigen synthetischen IDs | **erledigt** | [nachweise/](nachweise/) |
| Echter Lauf mit realen Daten | **offen**: Hardwareübergabe, Sensorbeleg und Testperson fehlen | – |
| Gemeinsame Auswertung Aufwand / Nutzerhilfe / nutzbare Messstellen | **offen**: Felder in der Laufkonfiguration (`effort`) und im Übergabeprotokoll vorhanden | – |

## 1. Liste gegen Karte/Hinweise

**Aufgabe (identisch in beiden Varianten):** „Welche erwarteten Messstellen liefern keine brauchbaren aktuellen Daten, und warum?“

**Szenarien (gleich schwer, je 6 erwartete Stationen):** pro Szenario genau eine Station nie gehört, eine pausiert (nur Heartbeats), eine mit Messung ohne Quellzeit, eine mit alter Position, zwei liefern korrekt. Die Stationsnamen und die Rollen der Fälle wechseln zwischen Szenario A und B.

**Varianten:**

- *Liste:* nur Übersicht ohne Hinweise-Tab und ohne Karte (Tabs ausblenden oder nur den Journal-Export als Tabelle).
- *Karte/Hinweise:* vollständige Oberfläche.

**Ablauf:** Person 1 beginnt mit Liste/A, dann Karte/B. Person 2 beginnt mit Karte/A, dann Liste/B. Antworten vor Einsicht in die Lösung schriftlich festhalten. Szenarien als Testläufe (`mode: test`) einspielen. Die Einspielung bleibt als synthetisch gekennzeichnet.

| Messgröße | Liste A | Liste B | Karte A | Karte B |
|---|---|---|---|---|
| richtige Diagnosen (von 4 Fehlerfällen) | | | | |
| falsche Entwarnungen („alles in Ordnung“ trotz Fehler) | | | | |
| Zeit bis zur vollständigen Antwort | | | | |
| Hilfeversuche | | | | |
| Belege korrekt geöffnet | | | | |

**Entscheidungsregel:** Bei gleicher Qualität und gleichem Aufwand bleibt die Liste der Standard. Hinweise und Karte kommen nur in den Pilotumfang, wenn sie bei dieser Aufgabe messbar helfen.

## 2. Vorhandene Software

| System | Was es laut Dokumentation kann | Anschluss an den heutigen Aufbau | Ergebnis |
|---|---|---|---|
| [Meshtastic](https://meshtastic.org/docs/introduction/) | Dezentrale Textnachrichten, Telemetrie, Knotenliste über LoRa | Die [unterstützte Hardware](https://meshtastic.org/docs/hardware/devices) nutzt LoRa-Transceiver (Semtech SX126x/SX127x, LR11xx). Der CC1101 beherrscht keine LoRa-Modulation. Ein Vergleich verlangt also anderen Funk. | Mit dem vorhandenen CC1101-Aufbau **nicht testbar**. Integrationsaufwand mindestens: LoRa-Boards beschaffen, Meshtastic flashen, Sensoren an Meshtastic-Telemetrie anpassen |
| [MeshMonitor](https://meshmonitor.org/) | Selbst gehostete Ansicht für Nachrichten, Knoten, Telemetrie, Topologie eines Meshtastic-Netzes | Setzt einen Meshtastic-Knoten als Datenquelle voraus | **Nicht testbar** ohne Meshtastic-Netz. Mit Meshtastic-Hardware wäre es die faire Referenz für die Betriebsübersicht |
| [The Things Network / LoRaWAN](https://www.thethingsnetwork.org/docs/lorawan/architecture/) | Gateways empfangen, Netzwerkserver führt Mehrfachempfang zusammen | Ebenfalls LoRa. Gateway und Konto nötig | **Nicht testbar** mit dem vorhandenen Funk |

**Schlussfolgerung (begründet, nicht gemessen):** Für den CC1101-Aufbau gibt es in diesem Vergleichsfeld keine Fremdsoftware, die ohne Hardwarewechsel dieselbe Aufgabe übernimmt. Daraus folgt **keine** Überlegenheit von Fusion. Es zeigt nur, dass die Funkwahl die Vergleichsmöglichkeiten bestimmt. Wenn das Team ohnehin auf LoRa wechseln würde, wäre Meshtastic + MeshMonitor + ein kleiner Adapter für Sollbestand/Übergabe die günstigere Variante und zuerst zu prüfen. **Fehlende Zugriffsmöglichkeit:** keine LoRa-Hardware im bekannten Kit (laut Übergabe unbestätigt), kein laufendes Meshtastic-Netz.

## 3. Softwarelast

Werkzeug: `python src/loadtest.py`. Es nutzt eindeutige synthetische IDs, einen temporären Speicher und den echten HTTP-Dienst im selben Prozess. Ergebnisse mit Gerät, Rate, Laufzeit, Latenzen, fehlenden IDs, Export-/Importgröße und Python-Speicherspitze liegen in [nachweise/](nachweise/). Das ist eine Softwarelast des Laptopdienstes, **kein Funknachweis**.

## 4. Echter Tageslauf (offen)

Vor dem Lauf in der Laufkonfiguration festhalten: Sollbestand mit Kanälen und Altersgrenzen, Ortsanforderung, Abnahmezeitpunkt (`acceptanceAt`), Vorbereitungsstunden, Personenstunden, Kosten (`effort`). Während des Laufs USB-Sitzungen über die Oberfläche (jede Lücke wird protokolliert). Danach:

| Feld | Quelle |
|---|---|
| erwartet / jemals gehört / am Abnahmezeitpunkt erfüllt / unbekannt | Ergebnis zum Abnahmezeitpunkt |
| Zeit bis zur ersten nutzbaren Messstelle, bis alle nutzbar | `result.firstUsableAt`, `result.allUsableAt` relativ zum Laufbeginn |
| Erfassungslücken | Sitzungen/Lücken |
| Vorbereitung, Personenstunden, Kosten, Nutzerhilfe | `effort`, Übergabeprotokoll |
| Kosten je erfüllter Station | Kosten ÷ erfüllte erwartete Stationen. Bei null Erfolgen stehen Gesamtkosten und null |

Das Tagesziel wird nur am vorher vereinbarten Zeitfenster bewertet. Ein kleiner Tischversuch erlaubt keine Hochrechnung auf viele Stationen.
