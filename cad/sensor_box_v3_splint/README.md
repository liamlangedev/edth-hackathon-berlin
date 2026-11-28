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

---

# Abwurf-Rig für Drohnen (4 Boxen)

Kein Ballon mehr: Das Rig wird unter eine Drohne geschnallt und trägt 4 Boxen. **Am Rig ist keine Elektrik.** Jede Box hängt an einer starren Lasche des Rigs, die durch einen Schlitz im Deckel greift. Der Bogen-Splint der Box fährt durch das Auge der Lasche. Auf Funkbefehl dreht der Servo der Box 60°, und die Box fällt. So kann man die Boxen einzeln nacheinander abwerfen.

| Datei | Inhalt |
|---|---|
| stl/rig_01_abwurf_4x.stl | Rig, 217,6 × 145,6 × 15,2 mm, ca. 59 g PLA |
| stl/box3_02b_deckel_drohne.stl | Deckel mit Laschenschlitz statt der zwei Leinenlöcher (für Drohnen-Boxen diesen Deckel nehmen) |
| gcode/Abwurf_Rig_4x_MK4_06_schnell.bgcode | Rig, 1 h 30 min |
| gcode/Sensor_Box_v3_Drohne_MK4_06_schnell.bgcode | eine komplette Box (mit Drohnen-Deckel), 1 h 14 min |

**Schnellere Druckeinstellungen:** eure eigenen Werte (0,32 mm Schicht, 2 Wände, 10 % Grid) statt 0,2 mm / 3 Wände / 20 % Gyroid. Box: 1 h 46 min → 1 h 14 min. Mehr Tempo begrenzt die Durchflussmenge (15 mm³/s) eurer 0,6er Düse.

**Aufbau:**
- Linke Boxen: Antenne nach links, rechte Boxen: um 180° gedreht, Antenne nach rechts.
- Pro Box: 4 Auflagenoppen auf dem Deckel, 4 L-Führungen an den Ecken (12 mm tief, 0,8 mm Spiel) gegen Pendeln und Verkanten.
- Mitte: Nabe 64 × 64 mm mit 4 Schlitzen für 25-mm-Klettgurte um den Drohnenkörper; außen Kabelbinder-Löcher für Landegestell/Arme.
- Je Box eine Öse für die Reißleine des Schirmfachs.

**Einsetzen:** Servo der Box auf AUF → Box von unten in die Führungen schieben, bis die Lasche im Deckelschlitz sitzt → Servo auf ZU. Geprüft im Modell: Lasche greift, Arm dreht frei, offene Box fällt kollisionsfrei, Antennen der 4 Boxen berühren sich nicht.

**Nutzlast gesamt:** 4 × ca. 102 g + 59 g Rig ≈ 470 g. Die Drohne braucht dafür etwa einen 7-Zoll-Rahmen oder größer.

**Abwurfhöhe:** Der Fallschirm braucht etwa 10–15 m, um sich zu öffnen. Unterhalb davon lieber ohne Schirm aus 2–3 m abwerfen (Aufprall ca. 6–8 m/s).
