# Hardware-Research: Was steckt schon in unserem Sensor-Kit?

**Scope:** stationärer Sensor-Prüfstand, keine Träger- oder Abwurfintegration. Die Analyse unten bezieht sich auf den älteren Prüfstand `c8d4a03`. Der neuere Aufbau (PR #5) und seine lokale Erfassung sind in [Basisstation und Energieoptionen](basisstation-fusion.md) beschrieben. Keine der beiden Beschreibungen ersetzt einen Mitschnitt vom konkret angeschlossenen Board.

## 1. Drei physische Geräte gemeldet, zwei Funkrollen im Repo belegt

| Teil | Gemeldet / dokumentiert | Offener Beleg am physischen Gerät |
|---|---|---|
| Node A und Node B | Zwei Node-Boxen laut Team. Der [Firmware-Stand `c8d4a03`](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) dokumentiert **einen** ESP8266-Sender, `NODE_ID = 1`. | Aufdruck beider Boards/Module, geflashter Build, jeweils die tatsächliche Serienausgabe. Zwei Gehäuse belegen nicht, dass zwei Geräte unabhängig messen. |
| Basis | ESP8266 laut Erinnerung des Teams. Die README zu `c8d4a03` zeigt **ESP32 DevKit (WROOM-32D)** als USB-Empfänger. Der Empfängersketch enthält Zweige für beide Controller. | Nicht aus der Chipfamilie schließen. Am PC nach dem tatsächlich eingebauten Board und seiner Ausgabe schauen. |
| CC1101 | Firmware nennt Ebyte `E07-M1101D`, ohne Suffix. Es gibt Varianten mit anderer Antenne. | Aufdruck und Foto je Modul: SMA-Anschluss, Federantenne oder anderes Board? Die Demo-Version nicht mit einer Produktentscheidung verwechseln. |
| Servos | Laut Team vorhanden. In den geprüften Sender- und Empfängersketches kein Servo-Code. | Getrennt inventarisieren. Für den Funk-/Sensornachweis nicht nötig; für den Tischlauf vorhandene Bewegungsmechanik getrennt lassen. |
| Umweltmessung | `value` in der aktuellen Sendefirmware ist **Uptime in Sekunden**, kein Temperatur-, Schall- oder anderer Messwert. | Welche Sensorplatine ist tatsächlich montiert? Ein realer Wert muss mit Messgröße und Einheit oder ausdrücklich als Rohwert angezeigt werden. |

Die zwei relevanten Meldungen bei **115200 Baud**: `CC1101 transmitter ready.` für den dokumentierten Sender und `CC1101 receiver ready. Waiting...` für den Empfänger. Ein anschließendes `Sent #…` bzw. `Got from node …` bestätigt den jeweiligen **Sketch**, nicht den Chiptyp. Falls keine Meldung kommt: Aufdruck, USB-Port und aktuellen Build prüfen; aus fehlender Ausgabe keine Rolle ableiten. Den Port nur in einem Programm gleichzeitig öffnen. Kein Flashen nur zur Identifikation.

## 2. Konkreter Firmware-Befund: `lost` ist im Zwei-Sender-Aufbau nicht pro Node

In [`cc1101_receiver.ino`](https://github.com/janburhoffAI/edth-hackathon-berlin/blob/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz/cc1101_receiver/cc1101_receiver.ino) setzt `checkLostMessages()` **einen globalen `lastCounter`** nach jedem Paket. `nodeId` kommt erst in der Textausgabe vor, nicht bei der Berechnung. Beispiel offline nachgerechnet:

| Empfang in Reihenfolge | `lost` laut Sketch | Was tatsächlich fehlt |
|---|---:|---|
| A #10 | 0 | A: erster beobachteter Wert |
| B #1 | 0 | B: erster beobachteter Wert |
| A #11 | **9** | Nichts: A #10 → #11 ist lückenlos |
| B #2 | **9** | Nichts: B #1 → #2 ist lückenlos |

Weitere Konsequenzen:

- Zwei Boards mit dem unveränderten Sendersketch würden dieselbe Kennung `1` melden. Das Dashboard hätte dann nur **eine** logische Quelle. Hardware-Inventar und beobachtete IDs getrennt erfassen.
- Die Sendersequenz steigt auch bei `ERROR`; eine Lücke beim Empfänger beweist nicht, dass der Funkweg die Ursache war. `SENT` ist keine Empfangsbestätigung. Der Sketch enthält **keine Boot-ID**; Neustart, Zählerüberlauf und verspäteter Empfang lassen sich nicht zuverlässig anhand der Sequenz unterscheiden.
- `received` und `crcErr` sind Empfängerzähler, keine pro Node nachgewiesenen Erfolgsquoten. Im Dashboard `receiverStats` als **Rohdiagnose** behandeln, nicht als Basisauswertung für zwei Sender. Ohne Senderlog oder anderen unabhängigen Nenner steht die Empfangsquote auf *unbekannt*.
- Der Branch berichtet **50/50 am Tisch**, aber das Repository enthält dafür keinen Rohmitschnitt. Selbst bei einer hypothetischen idealen Reihe aus 50 unabhängigen Versuchen ohne Fehler läge die einseitige 95-%-Obergrenze für die Ausfallquote bei rund 5,8 % (`1 − 0,05^(1/50)`). Reale Verluste können gehäuft auftreten. Weder der Bericht noch die Rechnung belegt 99 % Zustellung, Mehrhop-Empfang oder eine Entfernung.
- [TI DN505](https://www.ti.com/lit/an/swra114d/swra114d.pdf) definiert RSSI als HF-Eingangsleistung am Empfänger. `−67 dBm` identifiziert weder die Entfernung noch die Ursache eines Ausfalls. Bei LQI keine Prozentwerte oder Reichweite erfinden.

## 3. Kaufen oder vorhandene Teile nutzen?

| Kandidat | Nützlich für | Kosten / Grenze |
|---|---|---|
| **Vorhandene ESP8266-/ESP32-Boards plus CC1101** | Den dokumentierten stationären Datenpfad wiederholen, ohne die Elektronik auszutauschen. | Keine Beschaffung nötig, **falls** die Teile vollständig da sind. [Espressif](https://documentation.espressif.com/0a-esp8266ex_datasheet_en.html) führt den ESP8266EX als „Not Recommended for New Designs“. Das ist kein Grund, einen funktionierenden Prüfstand umzubauen, aber kein guter Default für einen neuen Hardwareentwurf. |
| **SHT40-Breakout** | Erster echter ziviler Messkanal: Temperatur und relative Feuchte. | [Sensirion-Datenblatt](https://sensirion.com/media/documents/33FD6951/6A7C10A0/HT_DS_Datasheet_SHT4x_V7.3.pdf), konkretes Adafruit-Breakout [7,95 € bei Eckstein](https://eckstein-shop.de/AdafruitSensirionSHT40Temperature26HumiditySensor-STEMMAQT2FQwiic). Nur Sensorplatine, nicht ganzer Node. Temperatur-/Feuchtewert am Tisch gegen ein separates Referenzgerät vergleichen; Herstellerdaten für den Chip sind keine Genauigkeit des fertigen Gehäuses. |
| **BME280-Breakout** | Alternative, **wenn Luftdruck eine Anforderung ist** oder schon ein Board vorhanden ist. Temperatur, Feuchte und Druck; Druck ist kein Wasserstand. | [Bosch-Datenblatt](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf), konkretes Adafruit-Breakout [16,90 € bei BerryBase](https://www.berrybase.de/adafruit-bme280-i2c-oder-spi-temperatur-feuchtigkeits.-druck-sensor). Nicht zusätzlich kaufen, wenn das SHT40-Profil genügt. |
| **Testo 174 H** | Gegenprobe ohne Funk: Temperatur-/Feuchte-Logger per USB auslesen. | [Herstellerseite](https://www.testo.com/en-UK/testo-174-h/p/0572-1741-01). Wenn spätere Auslesung den Nutzerbedarf erfüllt, fällt ein wesentlicher Grund für den Funkpfad weg. |
| **ELSYS ELT-2** | Kaufalternative für **stationäre** Außenmessung. Datenblatt: IP67, 94 × 59 × 35 mm, 60 g ohne bzw. 100 g inklusive Batterie laut Hersteller. | [Herstellerdatenblatt](https://elsys.se/public/datasheets/ELT2_Datasheet.pdf). LoRaWAN-Endgerät, kein Mesh-Relay und nicht mit dem vorhandenen CC1101-Empfänger austauschbar. Ausstattung je SKU prüfen: Beim [ELT2HP-Angebot](https://www.reichelt.de/de/de/shop/produkt/lora_wan_sensor_analog_digital-275434) sind Antenne und Batterie nicht enthalten; Empfangsinfrastruktur separat budgetieren. |

Preise sind Beispiele für einzelne Breakouts, inkl. MwSt., zzgl. Versand; keine Angebote für ein fertiges System oder gesicherte Lagerbestände. Bei der Wahl **vorhandener Sensor mit bekanntem Ausgang > Neukauf**. Ein SHT40 ist sinnvoll, wenn ihr für die Demo noch keinen nachvollziehbaren Umweltmesswert habt. Schall-/Flammenmodule nur bei geklärtem Einsatzzweck und verifizierter Messgröße erwägen; sie sind kein Shortcut zu Objekterkennung oder Alarmierung.

### Antenne: Erst die Demo-Hardware identifizieren

[Ebyte E07-M1101D-SMA](https://www.ebyte.com/product/57.html) hat einen SMA-Anschluss; [E07-M1101D-TH](https://www.ebyte.com/product/58.html) eine integrierte Federantenne. `CC1101` allein sagt weder, welche Antenne ihr habt, noch welche Modulvariante verbaut ist. Beide verlinkten Ebyte-Produktseiten schließen militärische und lebenssicherheitsrelevante Anwendungen ausdrücklich aus. Hersteller-Reichweitenangaben gelten für deren Aufbau und nicht für euren Prüfstand. Für den **genehmigten zivilen Tischversuch** die vorhandene, zum konkreten Modul gehörende Antenne dokumentieren; keine Produktantenne oder Reichweite daraus ableiten. Vor dem Senden gelten die konkreten Geräte-/Standortvorgaben und die einschlägige [SRD-Allgemeinzuteilung](https://www.bundesnetzagentur.de/DE/Fachthemen/Telekommunikation/Frequenzen/Allgemeinzuteilungen/start.html).

### Batterie: Das ganze Gerät zählt

Node ohne Laptop-USB messen, sofern die vorgesehene Versorgung das erlaubt; sonst als USB-Betrieb kennzeichnen. Boardregler, LED, USB-UART, Display und Sensor gehören in die Messung am Batterieeingang. Eine Chip-Angabe zum Schlafstrom ist kein Boardverbrauch. [Nordic PPK2](https://docs.nordicsemi.com/r/bundle/ug_ppk2/page/ug/ppk/ppk_power_supply.html) ist ein Beispiel für einen Stromprofiler; nur innerhalb seiner Geräte- und Lastgrenzen verwenden. Einschalt-/Messspitzen und durchschnittlichen Verbrauch getrennt protokollieren. Keine Laufzeit verkaufen, solange das Gesamtgerät unter dem benannten Profil nicht gemessen wurde. Wechselakku oder fester Akku bleibt offen; kein Akku muss für den ersten USB-Datenbeleg gekauft werden.

## 4. Erster Nachweis, ohne etwas neu zu entwickeln

**Arbeitsaufteilung für etwa 45–60 Minuten, wenn die Geräte zugänglich sind.** Für die ältere Funkdemo zuerst die Geräte- und Standortfreigabe klären. Für die Erfassung der neueren Basis siehe [Basisstation und Energieoptionen](basisstation-fusion.md).

1. **Inventar (10 Min.):** Geräte physisch A/B/Basis beschriften. Pro Gerät Controlleraufdruck, Funkmodul-Suffix, Sensoraufdruck, Versorgung und Build notieren. Unbekannt bleibt unbekannt. A und B einzeln identifizieren.
2. **Empfänger belegen (10 Min.):** Bei Freigabe unveränderten stationären Aufbau prüfen. USB-Startzeile plus einige `Got from node …`-Zeilen sichern. Falls kein Funk freigegeben ist, nur kabelgebundene Sensorausgabe bzw. das gekennzeichnete Parser-Fixture zeigen. Eine Zeile identifiziert das Format, keine Reichweite oder Quote.
3. **Zwei Quellen auseinanderhalten (10 Min.):** Für den zivilen Prüfstand Geräte nacheinander am Empfänger beobachten und die physische Beschriftung mit der ausgegebenen Kennung vergleichen. Gleiche oder nicht beobachtete IDs im Protokoll als offen markieren; zwei Kurven erst zeigen, wenn zwei unterschiedliche Quellen belegt sind. `lost` nicht als Ergebnis übernehmen.
4. **Einen echten Umweltwert belegen (15 Min.):** Falls bereits ein funktionierender Sensor vorhanden ist, zunächst direkt per USB am Node erfassen. Erwartete Einheit und Aufbau notieren, einfachen sicheren Reiz bzw. Vergleich zum Referenzgerät dokumentieren und Messwert im Dashboard wiederfinden. Ohne dazugehörige Firmware oder Hardware ist das ein offener Arbeitspunkt; Uptime sichtbar Uptime nennen. Der USB-Test beweist den Sensor→Laptop-Pfad, nicht Sensor→Funk→Laptop.
5. **Pause und Export (5 Min.):** Aufhören zu senden oder die kabelgebundene Messquelle pausieren, Erfassung und Quelle separat beurteilen. Rohzeilen und Laufexport als Nachweis sichern. Bei normalem Empfang ohne Quellzeit nur „zuletzt empfangen“ sagen, nicht „Messung ist frisch“.

Der Laptop-Parser für den dokumentierten Empfängertext ist bereits in [`capture.js`](../src/static/capture.js) vorhanden. Er übernimmt `sender/uptime`, RSSI/LQI und Rohdiagnostik. Für echte Sensorausgabe am Rechner gibt es bereits [`schemaVersion: 2`](local-platform.md#datenvertrag-ereignis); es besteht kein Grund, für den USB-Prüfstand ein neues Funkpaket zu entwerfen.

### Kurzvorlage zum Teilen mit dem Team

| Label | Board-Aufdruck | CC1101-Aufdruck/Suffix + vorhandene Antenne | Sensor / Servo sichtbar? | Stromquelle | Sketch/Commit | Erste USB-Zeile / Ausgabe-ID |
|---|---|---|---|---|---|---|
| A | | | | | | |
| B | | | | | | |
| Basis | | | | | | |

**Nachweise getrennt benennen:** `rx-table.txt` (wirklich aufgezeichnete Empfängerzeilen); `sensor-usb.txt` (echter kabelgebundener Messwert, falls vorhanden); Laufexport aus dem lokalen Dashboard. Das Repo-Fixture bleibt `dokumentiert, nicht aufgezeichnet`. Ein späteres „zwei Sensoren funken“ braucht echte Sensorwerte beider identifizierter Quellen im Empfängerlog. `20 km`, Relay, Video, Laufzeit und Trägerkapazität bleiben offene Aussagen.
