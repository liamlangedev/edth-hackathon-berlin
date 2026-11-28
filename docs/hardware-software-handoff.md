# Übergabe zwischen Hardware/Firmware und Plattform

Stand 28. November 2026. Laut Team läuft die CC1101-Verbindung bereits. Die konkrete Firmware und ihr Ausgabeformat liegen dem Softwareteil noch nicht vor.

## Auftrag an den Hardware-/Firmware-Verantwortlichen

Bitte den funktionierenden Stand so übergeben, dass wir die Laptop-Plattform mit echten Daten anschließen können.

1. Die aktuell laufende Firmware auf einen eigenen Branch stellen und Branch, Commit, Build- und Flash-Befehl angeben. Die verwendeten Boards, CC1101-Module und bestätigte Verdrahtung dokumentieren.
2. Beschreiben, was bereits praktisch funktioniert. Direkter Empfang, tatsächliche Weiterleitung und mehrere Weiterleitungsstufen jeweils mit dem vorhandenen Nachweis kennzeichnen.
3. Einen Empfangs-ESP32 als Zugang zum Laptop benennen. Für den ersten Anschluss bevorzugen wir USB-Serial. Baudrate, Port und einige echte Ausgabezeilen mitliefern.
4. Einen kurzen echten Empfangsmitschnitt ablegen. Dazu Quelle pausieren und wieder starten. Wenn Weiterleitung bereits läuft, ihre im Paket tatsächlich verfügbaren Informationen im Mitschnitt erklären.
5. Verfügbare Sensoren benennen und für einen vorhandenen Sensor erklären, wo Messwert und Einheit in der Ausgabe stehen.
6. Rückmelden, welche Felder des unten vorgeschlagenen Übergabeformats aus der bestehenden Firmware zuverlässig verfügbar sind. Fehlende Informationen bleiben als unbekannt erkennbar.

**Die erste brauchbare Übergabe besteht aus Firmware-Commit, Startanleitung, Baudrate und echten Ausgabezeilen.** Damit kann die Softwareanbindung beginnen. Das JSON-Format ist ein Vorschlag für die Schnittstelle zum Laptop und kann gemeinsam angepasst werden.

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
