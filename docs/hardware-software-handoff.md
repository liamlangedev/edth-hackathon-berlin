# Übergabe zwischen Hardware/Firmware und Plattform

Stand 28. November 2026, nach erneuter Prüfung des GitHub-Bestands. Der Branch [hardware/cc1101-433mhz bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) enthält Sender, Empfänger, Aufbauanleitung und eine Beispielausgabe. Laut README wurden auf dem Tisch 50 von 50 Nachrichten empfangen. Ein Rohmitschnitt für diese Angabe liegt in dem geprüften Dateibestand noch nicht vor. Die Hardware wurde in dieser Review-Sitzung nicht angeschlossen.

## Bestätigter Stand und nächster Schritt

Der Nutzer bestätigt, dass der letzte Commit des Hardwarebranches läuft. USB mit 115200 Baud und die Bedeutung der Felder sind im vorhandenen Quellcode und der README dokumentiert. Damit kann Claude die Softwareanbindung beginnen.

### Aufgabe für Claude im Softwareteil

- [ ] Die dokumentierten seriellen Textzeilen als Eingabe übernehmen und den ursprünglichen Text erhalten. Die bestehende Firmware ist die Referenz für das Ausgabeformat.
- [ ] Wenn der Empfänger am Laptop verfügbar ist, einige echte Zeilen in der Plattform speichern. „Mitschnitt“ bezeichnet diese gespeicherten Ausgabezeilen. Die Softwareanbindung erhält ihren eigenen Nachweisstand.
- [ ] Die im Code erkennbare Bedeutung der Felder im Parser und der Oberfläche abbilden.
- [ ] Neustart und Überlauf bei der Auswertung berücksichtigen. Ein zurückgesetzter Zähler allein erlaubt keine eindeutige Unterscheidung zwischen altem Paket und neu gestarteter Quelle. Diese Unsicherheit bleibt sichtbar.

| Bestehendes Feld | Bedeutung aus dem Quellcode |
|---|---|
| `nodeId` | Quellenkennung des Senders |
| `counter` | Auf 16 Bit begrenzter Nachrichtenzähler |
| `value` | Auf 16 Bit begrenzte Laufzeit des Senders in Sekunden |
| `RSSI`, `LQI` | Vom Empfänger ausgegebene Empfangsindikatoren |
| `received`, `lost`, `crcErr` | Lokale Zähler des Empfängerprogramms mit dessen jeweiliger Zähllogik |

Die ursprüngliche Neustartkennung und eine UTC-Entstehungszeit sind im geprüften Paketformat nicht vorhanden. Der Parser erhält daher für diese Angaben einen unbekannten Zustand. Die dokumentierte Beispielausgabe beschreibt Laufzeit. Für eine echte Sensoransicht muss eine tatsächlich angeschlossene Messquelle mit ihrer Einheit vorliegen.

### Noch vom Hardware-Verantwortlichen gebraucht

- [ ] Benennen, welche Sensoren tatsächlich verfügbar und angeschlossen sind. Ein vorhandenes Gerät mit Messgröße und Einheit ist ausreichend für den ersten Sensoranschluss.
- [ ] Bei Änderungen des laufenden Firmwarestands Commit oder Ausgabeänderung mitteilen.
- [ ] Falls der Softwareteil den Empfänger nicht selbst erreichen kann, wenige echte Ausgabezeilen kopieren. Das ermöglicht den Parserabgleich während die Geräte anderweitig verwendet werden.

Zusätzliche Zellen sind als mögliche Beschaffung genannt. Zelltyp, Spannung, Kapazität und vorgesehene Zuordnung sind noch offen. Der Hardware-Verantwortliche prüft die Versorgung anhand der tatsächlich verwendeten Komponenten.

## Aufteilung der Arbeit

| Teil | Verantwortung | Übergabe |
|---|---|---|
| Board, Funk und Sensoranschluss | Hardware/Firmware | Laufender Aufbau und bestätigte Konfiguration |
| Senden, Empfangen und vorhandene Weiterleitung zwischen Knoten | Firmware | Tatsächliche Fähigkeiten, Paketformat und reproduzierbarer Mitschnitt |
| Identitäten und Paketinformationen | Gemeinsam | Bedeutung von Quelle, Empfänger, Neustartkennung und Nachrichtenkennung |
| USB-/HTTP-Annahme auf dem Laptop | Plattform | Dokumentierte Schnittstelle mit Fehleranzeige |
| Duplikate, Datenalter und Empfangshistorie | Plattform | Nachvollziehbare Zustände mit Rohdaten |
| Topologieanzeige | Plattform | Verbindungen mit zugehörigen gemeldeten Ereignissen und Zeiten |
| Sensoransichten | Plattform | Werte, Einheiten, Herkunft und bekannte Zeitbasis |
| Aufgaben und Entscheidungen | Plattform/Team | Verantwortlicher, Status, Begründung und offener Nachweis |

Die eigenständige Weiterleitung gehört zur Firmware. Eine höhere Darstellungsschicht kann nur die Informationen auswerten, die sie tatsächlich erhält. Aus einem empfangenen Paket lässt sich ohne weitere Angaben kein vollständiger Netzpfad ableiten.

## Vorgeschlagene Schnittstelle zum Laptop

USB überträgt eine UTF-8-JSON-Zeile pro Ereignis. Alternativ kann dieselbe JSON-Nachricht per HTTP an den lokalen Dienst gesendet werden. Diese Hülle wird nach dem Empfang erzeugt und verändert für sich genommen das bestehende Funkpaketformat nicht.

```json
{
  "schemaVersion": 1,
  "kind": "telemetry",
  "nodeId": "source-device-id",
  "bootId": "source-boot-id-if-known",
  "messageId": "original-message-id-if-known",
  "generatedAt": null,
  "readings": [
    {"name": "temperature", "value": 21.4, "unit": "°C"}
  ],
  "reportedPath": [],
  "raw": "original received output if available"
}
```

Das Beispiel dient ausschließlich der Formatbeschreibung. Der Temperaturwert ist ein Beispielwert. Ob ein entsprechender Sensor vorhanden ist, ist offen.

| Feld | Bedeutung |
|---|---|
| `schemaVersion` | Für diesen Vorschlag `1` |
| `kind` | `telemetry`, `heartbeat` oder `raw` |
| `nodeId` | Identität der ursprünglichen Datenquelle, sofern bekannt |
| `bootId` | Neustartkennung der ursprünglichen Quelle, falls vorhanden |
| `messageId` | Ursprüngliche Nachrichtenkennung, falls vorhanden |
| `generatedAt` | Entstehungszeit mit Zeitzone bei bekannter UTC-Zeitbasis, sonst `null` |
| `readings` | Tatsächliche Messwerte mit Name, numerischem Wert und Einheit |
| `reportedPath` | Ausschließlich ein tatsächlich gemeldeter Pfad in seiner gemeldeten Reihenfolge |
| `raw` | Ursprüngliche Ausgabe für die Nachvollziehbarkeit |

Der Laptop ergänzt seine Empfangszeit. Die Uptime eines ESP32 ist keine UTC-Zeit. Eine durch das Relais neu vergebene Kennung identifiziert dessen Weiterleitungsereignis und ersetzt keine ursprüngliche Nachrichtenkennung.

Bei fehlendem Parser wird die Ausgabe zunächst als `raw` gespeichert. Für eine sichere Duplikaterkennung verwendet der erste Softwarestand die Kombination aus `nodeId`, `bootId` und `messageId`. Fehlen diese Angaben, zeigt die Plattform die Einschränkung an.

## Gemeinsamer Anschlussversuch

- [ ] Firmware-Stand und Hardwarekonfiguration sind benannt.
- [ ] Laptop empfängt und speichert echte Ausgabe.
- [ ] Eine echte Messung lässt sich vom angezeigten Wert zur Ausgabe zurückverfolgen.
- [ ] Pausieren der Quelle lässt ihren letzten Datenempfang altern.
- [ ] Weitere Relaismeldungen verändern das Alter des letzten Quelldatensatzes korrekt.
- [ ] Falls der reale Aufbau Duplikate oder verspätete Daten liefern kann, werden diese Fälle protokolliert und in der Anzeige geprüft.
- [ ] USB trennen und erneut verbinden erzeugt verständliche Verbindungszustände.

Offene Angaben zu Hardware und Protokoll werden gemeinsam in diesem Dokument ergänzt.
