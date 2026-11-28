# Hardware-Bauplan

Dieser Bauplan setzt [docs/plan.md](../docs/plan.md) und [docs/architecture.md](../docs/architecture.md) in Hardware um.
Er beschreibt, welche Knoten wir bauen, welche Teile wir brauchen, wie verdrahtet und gedruckt wird und wie wir jeden Schritt prüfen.

| Datei | Inhalt |
|---|---|
| [wiring.md](wiring.md) | Schaltpläne für jeden Knotentyp, Pinbelegung, Stromversorgung |
| [3d-print/README.md](3d-print/README.md) | Liste der Druckteile, Druckeinstellungen, Export der STL |
| [3d-print/parts.scad](3d-print/parts.scad) | Alle Druckteile als parametrisches OpenSCAD |
| [nrf24/](nrf24/README.md) | Getestete 2,4-GHz-Funkstrecke mit Arduino Nano + nRF24L01+ PA+LNA (Abdelhakim) |
| [dart/](dart/README.md) | Prototyp eines Abwurf-Gehäuses mit Fallschirm. **Nicht Teil der Demo**, Entscheidung des Teams offen |

---

## 1. Knoten im Überblick

Für die Demo bauen wir **5 Knoten und 1 Ersatz**.

| # | Knoten | MCU (Empfehlung) | Funk | Zusatz | Strom | Gehäuse |
|---|---|---|---|---|---|---|
| 1 | **Bodenstation** | ESP32 DevKit oder XIAO ESP32-S3 | CC1101 868 MHz, SMA-Antenne mit Groundplane | – | USB vom Laptop | Knoten-Gehäuse + Groundplane-Nabe am Stativ |
| 2 | **Bodenrelais 1** | XIAO ESP32-S3 / C6 | CC1101 868 MHz | – | LiPo 1000 mAh | Knoten-Gehäuse + Mast-Adapter |
| 3 | **Bodenrelais 2** | XIAO ESP32-S3 / C6 | CC1101 868 MHz | – | LiPo 1000 mAh | Knoten-Gehäuse + Mast-Adapter |
| 4 | **Ballon-Relais** | XIAO ESP32-S3 (leicht, 3 g) | CC1101 868 MHz, Dipol aus Draht | optional IMU (siehe unten) | LiPo 300–500 mAh | Ballon-Gondel |
| 5 | **Drohnen-/Mobil-Knoten** | XIAO ESP32-S3 | CC1101 868 MHz | GPS NEO-6M | LiPo 1000 mAh | Knoten-Gehäuse + Lenker-Halter |
| 6 | Ersatz | wie 2 | wie 2 | – | – | – |

### Warum alle Mesh-Knoten auf ESP32 laufen sollten

Mein Rat: Für Tag 1 laufen alle fünf Mesh-Knoten auf **einer** MCU-Familie (ESP32-S3/C6).
Der Plan sieht AES/ChaCha über mbedTLS vor, und das bringt der ESP32 mit. nRF52840 und MG24 haben andere Cores, andere Crypto-Bibliotheken und andere Eigenheiten beim Pin-Mapping.
Wer in zwei Tagen drei Plattformen gleichzeitig zum Laufen bringen muss, verliert den Nachmittag von Tag 1 mit Build-Problemen.

Die **Sense-Boards (nRF52840 / MG24)** kommen am Tag 2 als **Zusatzmodul** dazu und tragen nicht das Mesh:
- per Whisper-BLE als Handy-Anbindung neben der Bodenstation, oder
- als IMU-Logger in der Ballon-Gondel (Neigung und Wind), der getrennt mitfliegt.

Erst wenn das ESP32-Mesh steht, lohnt es sich, CC1101 auch direkt an ein Sense-Board zu hängen. Die Pinbelegung in [wiring.md](wiring.md) ist dafür schon gleich gehalten.

---

## 2. Stückliste (BOM)

Die Spalte „vorhanden“ füllt das Team beim Start aus. Preise sind grobe Richtwerte und nicht geprüft.

### Elektronik

| Teil | Menge | vorhanden | ca. € / Stk | Notiz |
|---|---|---|---|---|
| XIAO ESP32-S3 | 4 | ? | 8 | Relais, Ballon, Drohne, Ersatz |
| XIAO ESP32-C6 | als Ersatz für S3 | ? | 6 | gleiche Pinbelegung D0–D10 |
| ESP32 DevKit (WROOM) | 1 | ? | 6 | Bodenstation am Laptop |
| **CC1101-Modul, auf 868 MHz abgestimmt** | 6 | ? | 3–8 | **wichtig, siehe Abschnitt 2.1** |
| XIAO nRF52840 Sense | 1 | ja | – | Tag 2: Whisper-BLE / IMU |
| XIAO MG24 Sense | 1 | ja | – | Tag 2: Ersatz-Sense / IMU-Logger |
| nRF24L01(+) | 0–2 | ja | – | nur falls 2,4-GHz-Fallback gezeigt wird, sonst nicht nötig |
| GPS-Modul u-blox NEO-6M (GY-GPS6MV2) mit Patch-Antenne | 1 | ? | 8 | Drohnen-Knoten; alternativ Handy-GPS über BLE |
| LiPo 1S 3,7 V 1000 mAh (z. B. 503450) mit JST-PH-2.0-Kabel | 4 | ? | 6 | Relais 1+2, Drohne, Ersatz |
| LiPo 1S 3,7 V 300–500 mAh | 1 | ? | 5 | Ballon (Gewicht!) |
| Schiebeschalter SS12D00 | 5 | ? | 0,20 | in BAT+ |
| Elko 10 µF + Kerko 100 nF | je 6 | ? | 0,10 | direkt an VCC/GND des CC1101 |
| Lochraster 5×7 cm, Stiftleisten, Buchsenleisten | 1 Set | ? | 5 | Knoten als steckbare Platinen bauen |
| Dupont-Kabel F/F | 40 | ? | 3 | nur für den ersten Ping-Pong-Test |
| USB-C-Kabel (Daten!) | 3 | ? | – | eins pro Entwickler, nicht nur Ladekabel |

### Antennen und HF

| Teil | Menge | ca. € | Notiz |
|---|---|---|---|
| SMA-Antenne 868 MHz (Stab, 2–3 dBi) | 4 | 3 | nur wenn das CC1101-Modul eine SMA-Buchse hat |
| SMA-Buchse, Panel-Mount (Einbau, 1/4"-36) | 2 | 1 | Bodenstation + Groundplane-Nabe |
| Kupferdraht 1–1,5 mm (Schaltdraht starr) | 2 m | – | λ/4-Strahler und Radials selbst bauen |
| RG174-Pigtail SMA ↔ U.FL | 2 | 2 | optional, falls Antenne aus dem Gehäuse muss |

### Mechanik, Ballon, Feld

| Teil | Menge | ca. € | Notiz |
|---|---|---|---|
| Latex-Ballon 90 cm (36") | 2 | 3 | einer als Reserve; trägt grob 250–300 g netto |
| Helium-Einwegflasche (Party, ca. 0,4 m³) | 1 | 35 | reicht für ca. 1 großen Ballon; Rechnung in Abschnitt 6 |
| Drachenschnur / Dyneema 0,5 mm | 50 m | 5 | Fesselleine, auf die gedruckte Haspel |
| Klettband 20 mm, Kabelbinder 2,5 mm | 1 Set | 5 | Gehäuse an Mast/Lenker |
| Kamerastativ mit 1/4"-Gewinde | 2–3 | vorhanden? | Bodenrelais mindestens 1,5 m hoch (Fresnel, siehe Abschnitt 5) |
| Mutter 1/4"-20 UNC | 3 | 0,50 | in den Mast-Adapter einpressen |
| Schraube M8 × 40 + Mutter | 1 | 0,50 | Achse der Haspel |
| PETG- oder PLA-Filament | ~150 g | – | alle Druckteile zusammen |

### Werkzeug

Lötstation, Lötzinn, Seitenschneider, Abisolierzange, Multimeter (Pflicht: 3,3 V und Durchgang prüfen), Heißkleber, Isolierband, Schrumpfschlauch, Maßband oder Messschieber für die Antennenlänge.

### 2.1 Falle: Auf welche Frequenz ist das CC1101-Modul abgestimmt?

Der CC1101-Chip kann 300–928 MHz. Das **Anpassnetzwerk auf dem Modul** (Spulen und Kondensatoren vor dem Antennenpin) ist aber nur für ein Band ausgelegt.
Die billigen grünen 8-Pin-Module mit Spiralantenne sind fast immer auf **433 MHz** abgestimmt, auch wenn der Händler „433/868“ schreibt. Auf 868 MHz verlieren sie deutlich an Reichweite.

**Vor dem Bauen prüfen:**
1. Beschriftung oder Händlerangabe prüfen: Dort muss ausdrücklich 868 MHz (oder 868/915) stehen. Beispiele für solche Module sind das Ebyte E07-868MS10 (SMD) oder Module mit SMA-Buchse und dem Hinweis „868“.
2. Wenn nur 433-MHz-Module da sind, ist das kein Problem: **Wir funken dann im 433-MHz-Band** (433,05–434,79 MHz). Die Antennenlänge ändert sich auf λ/4 ≈ 16,4 cm, und in der Firmware wird nur die Frequenz umgestellt. Rechtliche Grenzen stehen in Abschnitt 7.
3. Alle Knoten müssen im gleichen Band laufen.

---

## 3. Bauablauf

### Schritt 0: heute Abend (Hardware-Verantwortliche/r, ca. 1 h)
1. Bestand zählen und die Spalte „vorhanden“ ausfüllen. Beim CC1101 das Band nach 2.1 prüfen.
2. Was fehlt, sofort bestellen oder für morgen früh besorgen (Elektronikladen, Baumarkt, Partyladen für Helium).
3. Druckteile drucken lassen (Reihenfolge in [3d-print/README.md](3d-print/README.md)). Die Gehäuse dauern am längsten.

### Schritt 1: Tag 1 vormittags, Ping-Pong auf dem Steckbrett
1. Zwei Knoten nur mit Dupont-Kabeln verdrahten (Schaltplan „Basis-Knoten“ in [wiring.md](wiring.md)).
2. **Vor dem Einstecken** mit dem Multimeter prüfen, dass VCC am CC1101 an 3V3 liegt und nicht an 5V. 5 V zerstört den CC1101.
3. RadioLib-Beispiel `CC1101_Transmit` / `CC1101_Receive` mit `radio.begin(868.0)` flashen.
   - Rückgabe `0` bedeutet, dass der Chip gefunden wurde.
   - Rückgabe `-2` (`RADIOLIB_ERR_CHIP_NOT_FOUND`) bedeutet einen Fehler im SPI-Kabelbaum, meist sind MISO/MOSI vertauscht oder CSN ist falsch.
4. RSSI ausgeben lassen. Auf 2 m Abstand sollte er zwischen -30 und -60 dBm liegen.

### Schritt 2: Tag 1 mittags, Knoten fest löten
Ab hier hält ein Dupont-Kabel keinen Außentest mehr durch.
1. Pro Knoten ein Stück Lochraster (ca. 30 × 50 mm) zuschneiden. XIAO und CC1101 kommen auf **Buchsenleisten**, damit man sie tauschen kann.
2. Die 6–7 Signalleitungen nach [wiring.md](wiring.md) mit Schaltdraht ziehen.
3. 10 µF und 100 nF so nah wie möglich an VCC/GND des CC1101 setzen.
4. Akku: JST-Kabel an die BAT+/BAT−-Pads auf der **Unterseite** des XIAO löten, Schalter in BAT+. Polung mit dem Multimeter prüfen, bevor der Akku angesteckt wird. Bei vertauschtem Akku ist der XIAO hinüber.
5. Durchgang jeder Leitung messen, dann Ping-Pong-Test aus Schritt 1 wiederholen.
6. Platine plus Akku ins Knoten-Gehäuse, Akku flach unten, Platine darüber, mit Klebepad fixieren.

### Schritt 3: Antennen bauen
| Band | λ/4 (Draht, mit Verkürzung ≈ 0,95) | λ/2-Dipol gesamt |
|---|---|---|
| 868 MHz | **8,2 cm** | 2 × 8,2 cm |
| 433 MHz | **16,4 cm** | 2 × 16,4 cm |

- **Bodenstation:** SMA-Panel-Buchse in die Groundplane-Nabe, Strahler 8,2 cm senkrecht nach oben, 4 Radials à 8,6 cm im 45°-Winkel nach unten (Löcher in der Nabe). Die Radials werden an den Lötring bzw. die Mutter der Buchse gelötet (Masse).
- **Relais und Drohne:** Fertige SMA-Antenne 868 MHz, oder ein 8,2 cm langer Draht direkt am ANT-Pad, senkrecht aus dem Gehäuse.
- **Ballon:** vertikaler Dipol. Ein 8,2-cm-Draht vom ANT-Pad nach unten durch das Röhrchen der Gondel, ein zweiter 8,2-cm-Draht vom GND-Pad direkt daneben nach oben, mit Klebeband an einer Aufhängeschnur.
- Alle Antennen **senkrecht** und am gleichen Knoten nie parallel zu Akku oder Kabeln führen. Gleiche Polarisation an allen Knoten.
- Ohne Antenne nie senden: Der CC1101 überlebt das zwar meist, die Messwerte sind dann aber wertlos.

### Schritt 4: Ballon-Relais
1. Gondel drucken (Ziel < 8 g), Platine und 300–500-mAh-Akku mit Kabelbindern fixieren.
2. **Gesamtgewicht wiegen** (Küchenwaage): Gondel, Elektronik, Akku, Antenne. Ziel unter 40 g.
3. Vier Schnüre an die Eck-Ösen, oben zu einem Punkt verknoten (Hahnepot), daran Ballon und Fesselleine.
4. Fesselleine auf die gedruckte Haspel, **Länge markieren** (z. B. alle 10 m ein Knoten), damit wir die Höhe ehrlich angeben können.
5. Zuerst 2 m Höhe im Raum testen, dann draußen.
6. **Plan B ohne Ballon:** Relais an einen Teleskopmast, ein Fenster im Obergeschoss oder auf ein Dach. Für die Demo zählt die Sichtverbindung, nicht der Ballon.

### Schritt 5: Drohnen-/Mobil-Knoten
1. Basis-Knoten plus GPS nach [wiring.md](wiring.md).
2. GPS-Patch-Antenne nach **oben**, nicht unter dem Akku. Der erste Fix im Freien kann 1–5 min dauern (Kaltstart).
3. Gehäuse mit Lenker-Halter und Kabelbindern ans Fahrrad, oder mit Klett im Auto hinter die Frontscheibe.

---

## 4. Prüfplan Hardware

| Prüfung | Wann | Bestanden, wenn |
|---|---|---|
| 3V3 an CC1101-VCC, kein Kurzschluss 3V3↔GND | vor jedem ersten Einschalten | 3,2–3,4 V, Durchgang 3V3/GND offen |
| `radio.begin()` | nach dem Verdrahten | Rückgabe 0 |
| Ping-Pong 2 m | Tag 1 vormittags | ≥ 95 % Zustellung |
| Ping-Pong 100 m im Freien | Tag 1 abends | ≥ 95 % Zustellung, RSSI notieren |
| Akkulaufzeit | über Nacht an Tag 1 | ein Relais läuft ≥ 6 h (Schätzung: ESP32-S3 + CC1101-RX ≈ 60–100 mA, 1000 mAh ≈ 10 h) |
| Ballon-Nutzlast | vor dem Aufstieg | Ballon hebt Gondel + 5 m Schnur sicher, Gewicht < 40 g |
| GPS-Fix | Tag 2 vormittags | Fix im Freien < 5 min, Position im Dashboard |
| Fall- und Wackeltest | vor der Demo | Gehäuse aus 1 m fallen lassen, Knoten sendet weiter |

Messwerte (Abstand, RSSI, Zustellquote) gehen als CSV nach `data/`.

---

## 5. Reichweite: was die Hardware realistisch schafft

Linkbudget mit nacktem CC1101, ohne PA:

| Größe | Wert |
|---|---|
| Sendeleistung | +10 dBm |
| Antennengewinn | 2 × 2 dBi |
| Empfindlichkeit bei 38,4 kbit/s | ca. -104 dBm (Datenblatt-Richtwert) |
| Fading-Reserve | 15 dB |
| zulässiger Pfadverlust | 10 + 4 − (−104) − 15 = **103 dB** |

Freiraumdämpfung bei 868 MHz: FSPL = 91,2 + 20·log10(d in km) dB. 103 dB entsprechen rund **4 km bei freier Sicht**. Bei 1,2 kbit/s (Empfindlichkeit ca. -110 dBm) sind es rund **8 km**. Mit weniger Reserve (5 dB, freie Sicht vom Ballon) liegen 12–25 km drin.

**Wichtig für die Bodenknoten:** Die erste Fresnel-Zone ist bei 868 MHz auf 1 km Abstand in der Mitte rund **9 m** breit. Ein Knoten, der auf dem Boden liegt, erreicht deshalb oft nur einige hundert Meter. Bodenrelais gehören auf ein Stativ (≥ 1,5 m) oder höher. Genau das ist das Argument für den Ballon, und genau so zeigen wir es in der Demo.

Für die Zahlen im Pitch rechnet `src/sim/coverage.py` (Plan) mit denselben Werten. Die Messwerte vom Tag 1 ersetzen die Datenblattwerte.

---

## 6. Ballon-Rechnung

- Helium trägt grob **1 g pro Liter** (auf Meereshöhe, Raumtemperatur).
- Ein 90-cm-Latexballon fasst ca. 380 l, trägt also ca. 380 g brutto. Der Ballon selbst wiegt ca. 40–60 g, bleiben ca. **300 g netto**.
- Unsere Nutzlast: Gondel ~8 g + XIAO 3 g + CC1101 3 g + Akku 10 g + Antenne 2 g + 30 m Schnur ~10 g ≈ **40 g**. Das reicht auch bei Wind, wenn der Ballon nur halb gefüllt ist.
- Eine Party-Einwegflasche (ca. 0,4 m³) reicht für **einen** großen Ballon. Für Reserve eine zweite Flasche einplanen oder mehrere 30-cm-Ballons (je ca. 10 g netto) bündeln.
- Wind drückt einen gefesselten Ballon schräg. Die tatsächliche Höhe ist dann kleiner als die Schnurlänge. Wenn eine IMU mitfliegt, loggt sie die Neigung.

---

## 7. Recht und Sicherheit (vor dem ersten Funken lesen)

Ich bin bei den folgenden Punkten nicht sicher, wie genau sie für unsere Demo greifen. Vor dem Außentest mit den Veranstaltern klären.

- **868 MHz:** Der Plan sendet in 869,40–869,65 MHz (bis 500 mW ERP, 10 % Duty-Cycle). Dieses Teilband ist nur **250 kHz breit**. Bei ca. 100 kHz Signalbandbreite passen dort nur **2 Kanäle**.
  **Echtes Frequenzspringen über viele Kanäle verlässt dieses Teilband.** Für FHSS über 863–870 MHz gelten andere Grenzen (niedrigere Leistung, andere Duty-Cycle-Regeln). Für die Demo deshalb: FHSS mit 2 Kanälen im Teilband zeigen, oder die vollen Sprungmuster nur bei minimaler Leistung im Raum. Die Grenzen vorher in der SRD-Allgemeinzuteilung der Bundesnetzagentur nachlesen.
- **Duty-Cycle im Mesh:** Ein 10-ms-Paket pro Sekunde ist 1 %. Weil beim Flooding jedes Relais jedes Paket weiterleitet, sendet ein Relais bei 5 Knoten mit 1 Hz Telemetrie bis zu 5 %. Das liegt unter 10 %, aber mehr Knoten oder mehr Paketrate kippen das.
- **433 MHz (Ausweichband):** 433,05–434,79 MHz, deutlich weniger Leistung erlaubt (Richtwert 10 mW ERP bei ≤ 10 % Duty-Cycle). Der CC1101 muss dann heruntergeregelt werden.
- **Ballon:** Gefesselte Ballons über einer bestimmten Höhe brauchen in Deutschland eine Erlaubnis der Luftfahrtbehörde. Berlin liegt zudem teilweise in der Kontrollzone des BER, und über Mitte gilt das Flugbeschränkungsgebiet ED-R 146. Unsere Annahme bis zur Klärung: Leine **≤ 30 m**, nicht in Mitte, Ballon nie loslassen, Haspel immer in der Hand.
- **LiPo:** Nicht im Gehäuse laden, beschädigte oder aufgeblähte Akkus sofort aussortieren, beim Löten am Akku die Pole nie gleichzeitig berühren.

---

## 8. Offene Punkte

- [ ] Bestand zählen, Spalte „vorhanden“ ausfüllen
- [ ] CC1101-Band prüfen (433 oder 868), danach Antennenlängen festlegen
- [ ] Zugang zu einem 3D-Drucker vor Ort klären (Hackathon-Makerspace?) oder heute Abend drucken
- [ ] Helium besorgen, Ballon-Erlaubnis bzw. Testgelände mit den Veranstaltern klären
- [ ] Entscheidung: Drohnen-Knoten mit NEO-6M oder Handy-GPS über BLE
