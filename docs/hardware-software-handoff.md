# Übergabe zwischen Hardware/Firmware und Plattform

Stand 28. November 2026, nach erneuter Prüfung des GitHub-Bestands. Der Branch [hardware/cc1101-433mhz bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) enthält Sender, Empfänger, Aufbauanleitung und eine Beispielausgabe. Laut README wurden auf dem Tisch 50 von 50 Nachrichten empfangen. Ein Rohmitschnitt für diese Angabe liegt in dem geprüften Dateibestand noch nicht vor. Die Hardware wurde in dieser Review-Sitzung nicht angeschlossen.

## Unmittelbarer Auftrag an den Hardware-Verantwortlichen

Bitte den vorhandenen Stand für den Laptopanschluss bestätigen und mit echten Aufzeichnungen übergeben.

- [ ] Bestätigen, welcher Commit tatsächlich auf Sender und Empfänger läuft. Abweichungen zum Branch benennen. Exakte installierte RadioLib- und Boardpaketversionen nennen, damit ein zweiter Rechner denselben Stand bauen kann.
- [ ] Einen unveränderten seriellen Mitschnitt des Empfängers einschließlich Startmeldung ablegen. Der dokumentierte Anschluss ist USB mit 115200 Baud. Im Mitschnitt eine normale Empfangsphase, Pause und Wiederaufnahme der Quelle sowie einen Quellenneustart mit Zeitnotizen erfassen.
- [ ] Die Bedeutung der ausgegebenen Felder bestätigen. Im geprüften Sender ist `value` auf 16 Bit begrenzte Laufzeit in Sekunden. Für einen Sensorwert werden Gerät, Messgröße und Einheit benötigt. Die vorhandene Laufzeit erhält im Dashboard eine entsprechende Bezeichnung.
- [ ] Dokumentieren, was beim Neustart und Überlauf von `counter` geschieht und ob eine ursprüngliche Neustartkennung oder UTC-Entstehungszeit vorhanden ist. Im geprüften Nachrichtenformat sind beide nicht enthalten. Die Software muss diese Grenzen für Datenalter und Duplikate kennen.
- [ ] Den gemeinsamen Anschlussversuch unten durchführen. Liefert der heutige Aufbau nur den dokumentierten Text, beginnt die Plattform mit dessen Rohaufnahme. Das vorgeschlagene JSON-Format weiter unten bleibt ein gemeinsam abzugleichender Schnittstellenentwurf.

**Erste Übergabe fertig, wenn:** Software kennt den laufenden Commit, kann den Empfänger nach Anleitung öffnen und hat eine echte Logdatei mit erklärten Feldern und Neustartverhalten. Ein tatsächlicher Sensornachweis folgt anhand eines vorhandenen Geräts. Die Sender-/Empfängerdateien auf dem geprüften Branch beschreiben eine direkte Verbindung. Weiterleitung steht dort unter den nächsten Schritten.

Die folgende ursprüngliche Checkliste bleibt für den Abgleich der vollständigen Übergabe verfügbar. Bereits im Branch dokumentierte Angaben können mit Commitverweis übernommen werden.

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
