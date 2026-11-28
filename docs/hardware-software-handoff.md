# Übergabe zwischen Hardware/Firmware und Plattform

**English starting point:** [Hardware and embedded developer — README](hardware-embedded-README.md).

Stand 28. November 2026, nach erneuter Prüfung des GitHub-Bestands. Der Branch [hardware/cc1101-433mhz bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) enthält Sender, Empfänger, Aufbauanleitung und eine Beispielausgabe. Laut README wurden auf dem Tisch 50 von 50 Nachrichten empfangen. Ein Rohmitschnitt für diese Angabe liegt in dem geprüften Dateibestand noch nicht vor. Die Hardware wurde in dieser Review-Sitzung nicht angeschlossen.

## Bestätigter Stand und nächster Schritt

Der Nutzer bestätigt, dass der letzte Commit des Hardwarebranches läuft. USB mit 115200 Baud und die Bedeutung der Felder sind im vorhandenen Quellcode und der README dokumentiert. Damit kann Claude die Softwareanbindung beginnen.

### Aufgabe für Claude im Softwareteil

- [x] Die dokumentierten seriellen Textzeilen als Eingabe übernehmen und den ursprünglichen Text erhalten. Die bestehende Firmware ist die Referenz für das Ausgabeformat. *Nachweis:* `src/static/capture.js` (`parseCc1101`), Test „documented CC1101 receiver output …“ in `src/test_capture.cjs` gegen das gekennzeichnete Fixture `data/fixtures/cc1101-receiver-documented.txt`. Jede Zeile behält `raw`.
- [ ] Wenn der Empfänger am Laptop verfügbar ist, einige echte Zeilen in der Plattform speichern. „Mitschnitt“ bezeichnet diese gespeicherten Ausgabezeilen. Die Softwareanbindung erhält ihren eigenen Nachweisstand. *Offen: Empfänger in dieser Sitzung nicht angeschlossen.*
- [x] Die im Code erkennbare Bedeutung der Felder im Parser und der Oberfläche abbilden. *Nachweis:* Zuordnungstabelle in [local-platform.md](local-platform.md#dokumentierte-cc1101-ausgabe).
- [x] Neustart und Überlauf bei der Auswertung berücksichtigen. *Nachweis:* Regel `sequence-reset`, Test `test_falling_counter_without_boot_id_stays_ambiguous`. Ein zurückgesetzter Zähler allein erlaubt keine eindeutige Unterscheidung zwischen altem Paket und neu gestarteter Quelle. Diese Unsicherheit bleibt sichtbar.

| Bestehendes Feld | Bedeutung aus dem Quellcode |
|---|---|
| `nodeId` | Quellenkennung des Senders |
| `counter` | Auf 16 Bit begrenzter Nachrichtenzähler |
| `value` | Auf 16 Bit begrenzte Laufzeit des Senders in Sekunden |
| `RSSI`, `LQI` | Vom Empfänger ausgegebene Empfangsindikatoren |
| `received`, `lost`, `crcErr` | Lokale Zähler des Empfängerprogramms mit dessen jeweiliger Zähllogik |

Die ursprüngliche Neustartkennung und eine UTC-Entstehungszeit sind im geprüften Paketformat nicht vorhanden. Der Parser erhält daher für diese Angaben einen unbekannten Zustand. Die dokumentierte Beispielausgabe beschreibt Laufzeit. Für eine echte Sensoransicht muss eine tatsächlich angeschlossene Messquelle mit ihrer Einheit vorliegen.

## Eigenständiges Arbeitspaket für Hardware/Embedded

**Ziel:** Einen vorhandenen batteriebetriebenen Sensoraufbau so fertigstellen, dass ein zweites Teammitglied ihn für einen zivilen lokalen Sensorversuch starten, seinen Zustand verstehen und echte Messwerte im Laptopprotokoll wiederfinden kann. Der Verantwortliche übernimmt diesen Aufbau vom vorhandenen Sender-/Empfängerstand bis zur vorführbaren Übergabe.

Die folgenden Aufgaben sind ein vorgeschlagener Arbeitsumfang aus der Nutzeranforderung nach einer Batterie je Station und echten Sensordaten. Verfügbare Boards, Sensoren und Zelltypen bestimmen die tatsächlich mögliche Stückzahl. Jede Aufgabe erhält ihren gemessenen oder noch offenen Stand.

### 1. Bestand und Versorgung je Station fertigstellen

- [ ] Vorhandene Boards und angeschlossene Sensoren mit einer Stationsbezeichnung zuordnen.
- [ ] Für jede tatsächlich vorgesehene Station die eigene Batterieversorgung anhand der eingesetzten Komponenten fertigstellen und prüfen.
- [ ] Zu jeder Station verwendete Versorgung und beobachtetes Startverhalten notieren. Zelltyp und tatsächliche Kapazitätsangabe aufnehmen, sobald bekannt.

**Ergebnis:** Die vorhandenen Stationen starten selbstständig und geben nach dem Wechsel von USB auf Batterie weiterhin den vorgesehenen Zustand aus. Ein zweites Teammitglied kann Versorgung und Einschalten anhand des Aufbaus nachvollziehen. Die Zahl fertiggestellter Stationen steht ausdrücklich im Bericht.

### 2. Einen echten Messkanal durchgängig liefern

- [ ] Einen tatsächlich vorhandenen Sensor mit einer verständlichen Messgröße auswählen und anschließen.
- [ ] In der Ausgabe Messgröße, Einheit, Stationszuordnung und tatsächlich verfügbare Zeitbasis dokumentieren. Der Softwareteil übernimmt die Übersetzung in seinen Ereignisvertrag.
- [ ] Einen ungefährlichen, zur Messgröße passenden Einfluss demonstrieren und die dabei tatsächlich ausgegebenen Werte festhalten.

**Ergebnis:** Eine Person kann eine physische Messquelle benennen und dieselben Werte am Empfänger wiederfinden. Ist kein Sensor vorhanden, steht das als konkrete Bestandslücke im Bericht. Die vorhandene Laufzeitausgabe trägt ihre entsprechende Bedeutung.

### 3. Fehlerverhalten nachvollziehbar machen

- [ ] Start des Senders, Start des Empfängers und einen Neustart jeweils beobachten und die tatsächlich verfügbaren Statusmeldungen festhalten.
- [ ] Bei einem fehlenden oder nicht lesbaren Sensor den Ausgang der Messung prüfen. Eine Fehleranzeige im Datenpfad darf keinen erfolgreichen aktuellen Messwert vortäuschen.
- [ ] Für einen absichtlich unterbrochenen Versuch die Pause und Wiederaufnahme dokumentieren, damit Software- und Geräteverhalten gemeinsam geprüft werden können.

**Ergebnis:** Die Software kennt die dokumentierten Ausgaben für Start, gültige Daten und vorhandene Fehlerfälle. Jeder Fall hat einen Beleg oder ist ausdrücklich als noch ungeprüft bezeichnet.

### 4. Batterielauf belegen

- [ ] Mit dem Team die für den nächsten Sensorversuch benötigte Betriebsdauer festhalten.
- [ ] Einen Lauf mit der tatsächlich vorgesehenen Versorgung beginnen und Beginn, beobachtete Unterbrechungen sowie Ende protokollieren.
- [ ] Bei kurzer verfügbarer Beobachtungszeit die gemessene Dauer angeben. Eine längere Laufzeitabschätzung erhält ihre Annahmen und ihren eigenen Nachweisstand.

**Ergebnis:** Für den nächsten Versuch ist bekannt, welche Station wie lange tatsächlich beobachtet wurde und welche Energieannahmen offen sind. Ein vorzeitig beendeter Versuch hat ein nachvollziehbares Ende.

### 5. Mehrere vorhandene Exemplare unterscheidbar halten

- [ ] Verwendete Kennungen und ihre sichtbare Zuordnung am Aufbau dokumentieren.
- [ ] Bei gleichzeitig betriebenen vorhandenen Quellen prüfen, ob ihre Ausgaben eindeutig den Geräten zugeordnet werden können.
- [ ] Nach einem Neustart die Zuordnung erneut prüfen und bekannte Grenzen der bisherigen Zählerausgabe an den Softwareteil melden.

**Ergebnis:** Eine zweite Person kann Geräte und empfangene Datensätze richtig zuordnen. Eine reine Anzeige mehrerer IDs erhält keinen weitergehenden Nachweis über Netzgröße oder Funkweiterleitung.

### 6. Build und Vorführung übergeben

- [ ] Den vorgeführten Firmware-Commit und genaue verwendete Bibliotheks-/Boardpaketversionen dokumentieren.
- [ ] Kurze Anleitung mit Einschalten, Empfänger öffnen, normaler Ausgabe, erkennbaren Fehlern und Ausschalten erstellen.
- [ ] Ein zweites Teammitglied die Vorführung anhand dieser Anleitung starten lassen und nötige mündliche Hilfe festhalten.

**Ergebnis:** Der Aufbau lässt sich vom zweiten Teammitglied starten. Eine Änderung der seriellen Ausgabe wird mit Commit und Beispiellog an den Softwareteil übergeben.

### 7. Gemeinsame Datenabnahme abschließen

- [ ] Mit dem Softwareteil einen realen Lauf in der Plattform speichern.
- [ ] Quelle, Messgröße, Einheit, Versorgung, Laufbeginn und tatsächlich verwendeten Firmwarestand dem Lauf zuordnen.
- [ ] Eine Empfangspause und das Wiedererscheinen echter Daten in Oberfläche und Rohprotokoll gemeinsam nachvollziehen.

**Ergebnis:** Ein dokumentierter echter Sensorlauf ist in der Software wieder auffindbar und als Aufnahme abspielbar, sobald deren Replaypfad bereitsteht. Noch offene Plattformfunktionen erhalten ihren eigenen Verantwortlichen.

**Reihenfolge:** Versorgung und echter Messkanal zuerst. Anschließend Fehlerverhalten und Batterielauf. Während der Beobachtungszeit können Anleitung und Buildinformationen ergänzt werden. Danach folgen Übernahme durch eine zweite Person und gemeinsame Datenabnahme.

**Übergabepaket:** Firmware-Commit, kurze Startanleitung, tatsächlich vorhandene Stationen samt Versorgung/Sensorzuordnung, ein echter Logausschnitt und ein knapper Bericht über die beobachteten Fälle. Die bestehende direkte Verbindung ist die Ausgangsbasis. Der Stand weiterer Netzwerkfunktionen wird anhand tatsächlich vorhandener Implementierungen und eigener Nachweise angegeben.

## Aufteilung der Arbeit

### Gemeinsamer Auftrag für modulare Sensoren

Der Nutzer möchte eine offene Sensorplattform. Erste Kandidaten aus seinem Kit heißen „Big Sound“ und Flammenmodul. Genaue Typen und verfügbare Ausgänge sind offen. CO₂-Messung ist als Wunsch genannt, ein passendes vorhandenes Gerät ist unbestätigt.

**Embedded-Verantwortlicher:** Unterstützte Module über gemeinsame Treiberfunktionen initialisieren, lesen und mit Status ausgeben. Ein weiteres unterstütztes Modul ergänzt einen Treiber und ein Profil. Die konkrete Anschlusstechnik hängt vom Modul ab. Automatische Erkennung oder Wechsel während des Betriebs benötigt einen eigenen Nachweis.

- [ ] Aufdruck und tatsächlich verfügbare Ausgänge der beiden vorhandenen Module am Aufbau feststellen. Für jeden Ausgang Messgröße, Rohwert oder belegte Einheit und Bedeutung eines Schwellwerts dokumentieren.
- [ ] Modulinstanz innerhalb einer Station eindeutig kennzeichnen. Zwei gleiche Module bleiben unterscheidbar. Pro Kanal Namen, Typ, Einheit, Profilversion und unterstützte Statusangaben beschreiben.
- [ ] Konfigurierte Fähigkeiten und aktuell bestätigten Geräte-/Lesestatus melden. Fehler, abgesteckt, unbekannt und gültiger Nullwert erhalten unterschiedliche Bedeutung.
- [ ] Mit dem Softwareteil vereinbaren, wie Beschreibung und Revision am Empfänger und in der Plattform bekannt werden. Ein anfänglicher Dateiimport kann diese Beschreibung liefern, wenn er Firmwarestand und Modulkonfiguration eindeutig zugeordnet ist.
- [ ] Aufnahme des zweiten Moduls vorführen und beim ersten Modul Messwert- und Quellenzuordnung erhalten.

**Claude im Softwareteil:** Beschreibungen der Modulinstanzen speichern und daraus eine generische Ansicht mit Wert, Bedeutung, Quelle, Status und Zeit erzeugen.

- [ ] Den gemeinsamen Vertrag ausdrücklich versionieren und den aktuellen Parser/Validator kompatibel erweitern. Aktuell sind bei `schemaVersion: 1` nur `raw`, `heartbeat` und `telemetry` zulässig. Eine Fähigkeitsnachricht braucht eine entsprechende Implementierung.
- [ ] Numerische Rohwerte, Werte mit belegter physikalischer Einheit und boolesche Schwellwertmeldungen unterstützen. Der aktuelle Messwertvalidator nimmt nur Zahlen mit einer nichtleeren Einheit an. Neue Wertearten und der Umgang mit alten Ereignissen sind im Vertrag festzulegen.
- [ ] Messkanäle anhand von Station, Modulinstanz und Kanal führen. Profilrevision und Änderungen von Einheit oder Bedeutung bleiben in Historie und Replay erhalten.
- [ ] Unbekannte Profile samt Originaldaten anzeigen. Die Plattform zeigt fehlende Metadaten und hält die Zuordnung bis zur Klärung offen.
- [ ] Erwartete Fähigkeit, aktuelle Verbindung zum Modul, Lesefehler und Alter der letzten Messung unterscheiden. Eine neu gemeldete Fähigkeit erhält erst mit einem gültigen Datensatz einen Messwert.
- [ ] Beschreibungen am Empfänger und in der Plattform nachvollziehbar machen. Eine vollständige Verteilung aller Sensormetadaten an weitere Stationen hängt davon ab, ob dort eine konkrete Anwendung diese Informationen braucht.

**Abnahme:** Im zivilen Tischversuch liefert eine Station die geprüften Ausgänge des ersten Moduls. Nach Ergänzung des zweiten unterstützten Moduls zeigt die Plattform beide aus ihren Profilen. Ein Lesefehler erzeugt den entsprechenden Status. Gültiger Nullwert und boolescher Schwellwert bleiben korrekt. Ein unbekanntes Profil erzeugt keine erfundene Einheit. Export und Replay behalten Beschreibungsversion, Messwerte und Status bei.

„Big Sound“ ist zunächst eine Produktaufschrift. Das Profil bezeichnet die tatsächlich gelesene Größe. Beim Flammenmodul gilt dieselbe Zuordnung zum realen Ausgang. Angaben in Dezibel, CO₂-Konzentration oder ein behauptetes Brandereignis brauchen jeweils eine geeignete, belegte Messgrundlage.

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

### Umgesetzter Softwarevertrag (Stand fusion-all, 28.11.2026)

`schemaVersion: 1` bleibt unverändert gültig. `schemaVersion: 2` ergänzt Fähigkeitsbeschreibungen (`kind: "capabilities"`), Modulinstanzen, Wertearten (`numeric`/`raw`/`boolean`), Lesestatus (`ok`/`error`/`disconnected`/`unknown`) und gemeldete Positionen. Die vollständige Beschreibung steht in [local-platform.md](local-platform.md#datenvertrag-ereignis). Beispiel für die beiden genannten Kitmodule (Kanalnamen und Bedeutungen sind **Platzhalter**, bis der Aufbau sie bestätigt):

```json
{"schemaVersion": 2, "kind": "capabilities", "nodeId": "cc1101:1", "profileVersion": "kit-0.1",
 "firmware": "hardware/cc1101-433mhz@<commit>",
 "modules": [
  {"module": "sound-1", "type": "Big Sound (Aufdruck)", "channels": [
    {"channel": "level", "valueType": "raw", "unit": null, "meaning": "Analogausgang, ADC-Rohwert"},
    {"channel": "triggered", "valueType": "boolean", "meaning": "Digitalausgang über Poti-Schwelle"}]},
  {"module": "flame-1", "type": "Flammenmodul", "channels": [
    {"channel": "detected", "valueType": "boolean", "meaning": "Digitalausgang"}]}]}
```

Messung dazu: `{"module": "sound-1", "channel": "level", "valueType": "raw", "value": 0}`. Lesefehler: `{"module": "flame-1", "channel": "detected", "valueType": "boolean", "status": "error"}`. Die Beschreibung kann alternativ einmalig per Datei importiert werden (`origin: "import"`). Sie ergibt denselben Zustand.

### Minimale Rückfragen an Hardware/Firmware

1. Gibt es eine Neustartkennung (z. B. Zufallswert beim Boot) für das Funkpaket? Ohne sie bleibt die Duplikaterkennung für CC1101-Quellen abgeschaltet. Ein fallender Zähler bleibt mehrdeutig (Hinweis `sequence-reset`).
2. Welche Ausgänge haben „Big Sound“ und Flammenmodul am realen Aufbau (analog/digital, Pin), und wie sollen sie im Paket oder in der USB-Zeile erscheinen? Das Paket hat heute nur `value` (Uptime).
3. Soll der Empfänger künftig JSON-Zeilen (`schemaVersion: 2`) ausgeben? Dann entfällt der Textparser. Die Textzeile bleibt als `raw` erhalten.
4. Gibt es eine UTC-Zeitbasis an der Quelle (GPS/RTC)? Sonst bleibt das Datenalter jeder Messung „unbekannt“ und eine Abnahme „frisch“ ist nicht möglich. Die Erfolgsprüfung meldet dann `unknown`.

## Gemeinsamer Anschlussversuch

- [ ] Firmware-Stand und Hardwarekonfiguration sind benannt.
- [ ] Laptop empfängt und speichert echte Ausgabe.
- [ ] Eine echte Messung lässt sich vom angezeigten Wert zur Ausgabe zurückverfolgen.
- [ ] Pausieren der Quelle lässt ihren letzten Datenempfang altern.
- [ ] Weitere Relaismeldungen verändern das Alter des letzten Quelldatensatzes korrekt.
- [ ] Falls der reale Aufbau Duplikate oder verspätete Daten liefern kann, werden diese Fälle protokolliert und in der Anzeige geprüft.
- [ ] USB trennen und erneut verbinden erzeugt verständliche Verbindungszustände.

Offene Angaben zu Hardware und Protokoll werden gemeinsam in diesem Dokument ergänzt.
