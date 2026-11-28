# Sensor-Box v3: Splintauslöser (ohne MOSFET)

103,2 × 67,2 × 34 mm, ca. 102 g mit Elektronik. Druck: ca. 55 g PLA, 1 h 46 min (MK4, 0,6er Düse, eine Platte).

## Änderungen zu v2
- **34 mm hoch** statt 13 mm: DuPont-Stecker passen von oben auf die Stiftleisten (~22 mm Luft).
- **Splintauslöser statt Brenndraht:** SG90 steht aufrecht dort, wo die LED war. Auf der Welle sitzt ein Arm mit **Bogen-Splint** (Radius 12 mm um die Welle). Der Splint läuft durch zwei Ösen am Deckel und durch die Leinenschlaufe. Der Leinenzug drückt quer auf den Bogen, also nicht als Drehmoment auf den Servo. Auslösen: 60° drehen.
- **KY-009 LED, Brennfenster, MOSFET-Tasche entfernt.**
- **SMA-Antenne:** Wand an der Buchse 2,2 mm. Antennenmutter außen festziehen, das Modul (E07-M1101D, umgedreht: Stifte oben) wird an die Wand geklemmt. Mit den Distanzscheiben (0,5 / 1,0 mm) innen zwischen Flansch und Wand kann man die Höhe/Klemmung anpassen.
- **Schirmfach im Deckel:** Mulde ca. 40 × 32 × 8 mm (≈ 10 cm³, reicht für einen 30–40-cm-Nylonschirm). Im Fachboden zwei Ø-3-mm-Löcher mit Verstärkung für die Schirmleinen. Darauf eine bündige Klappe mit 2 Rastnasen und 2 Löchern für die Reißleine. Box hängt flach.
- **Kabelführung:** 3 Kabelbinder-Ösen am Boden, 4 Kabelhaken oben an den Wänden, Laschenstützen am Servo mit Kabelbinder-Loch, Lücken in allen Rahmen.

## Teile (stl/)
| Datei | Druck |
|---|---|
| box3_01_unterteil | Boden unten, ohne Stützen |
| box3_02_deckel | Oberseite aufs Bett |
| box3_03_ausloese_arm | 25 Zähne, Spiel 0,15 (wie Passungstest „3“) |
| box3_04_sma_distanzscheiben | 0,5 und 1,0 mm |
| box3_05_schirmfach_klappe | Oberseite aufs Bett |
`ref_*` sind nur Referenzmodelle, nicht drucken.

## Zusammenbau
1. Servo von oben in die Tasche, Laschen auf die Stützen, mit Kabelbinder sichern. Servokabel hinten raus.
2. Platinen in die Rahmen. CC1101: SMA durch die Wand, Antenne außen anschrauben.
3. Kabel mit Kabelbindern an die Ösen, oben in die Haken legen.
4. Servo auf **AUF** (90°), Arm aufstecken, Deckel aufrasten.
5. Leinenschlaufe von oben durch beide Leinenlöcher führen, Servo auf **ZU** (30°): Splint fährt durch die Schlaufe.
6. Schirmleinen durch die zwei Löcher im Fachboden, Knoten innen.
7. Schirm locker zickzack falten, ins Fach legen. Kappenspitze mit dünnem Faden an die Klappe binden.
8. Reißleine (ca. 30–50 cm) durch die Klappenlöcher, Klappe einrasten, anderes Ende an die Ballonleine.
   Ablauf: Servo löst → Box fällt → Reißleine reißt Klappe ab → Klappe zieht Schirm raus → Faden reißt → Box schwebt.

## Verdrahtung
SG90: Signal → GPIO 13, Plus → 5 V (VIN, bei USB-C-Versorgung), Minus → GND. Sketch: `firmware/splint_ausloeser.ino` (Bibliothek ESP32Servo). Der Servo wird nach jeder Bewegung stromlos geschaltet.

## Geprüft
Keine Kollisionen geschlossen; Arm dreht 0–60° frei; nach 60° ist die Leine frei; Deckel lässt sich bei offenem Arm aufsetzen; Servo lässt sich von oben einsetzen.

## Fallgeschwindigkeit
(102 g) taumelnd ~17 m/s, flach ~14 m/s, mit 30-cm-Schirm ~5 m/s, mit 40-cm-Schirm ~3,9 m/s.
