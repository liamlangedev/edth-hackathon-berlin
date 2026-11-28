# Sensor-Drop für die Drohne: Servo im Rig

**Neu:** Der Servo sitzt nicht mehr in der Box, sondern im Rig an der Drohne. **Ein SG90 wirft zwei Boxen nacheinander ab.**
Die Box enthält nur noch Elektronik + eine **T-Lasche**, die von innen durch den Deckel gesteckt wird.

| Druckdatei (MK4S, 0,6er Düse, schnell) | Inhalt | Zeit / Filament |
|---|---|---|
| gcode/MK4S_06_2_Boxen.bgcode | 2 komplette Boxen (Unterteil, Deckel, Schirmbecher, Klappe, T-Lasche) | 3 h 22 min, 133 g |
| gcode/MK4S_06_Rig_Modul_2_Arme.bgcode | 1 Rig-Modul + Servo-Wiege + 2 Doppel-Arme (einer Ersatz) | 1 h 30 min, 53 g |
| gcode/MK4S_06_Bruecke_4er.bgcode | Brücke, nur für 4 Boxen | 40 min, 29 g |

- **2 Boxen:** 1 Platte Boxen + 1 Platte Modul → ca. 270 g flugfertig, 1 Servo.
- **4 Boxen:** 2 Platten Boxen + 2 Platten Modul + Brücke → ca. 570 g, 2 Servos. Zweites Modul um 180° gedreht danebenlegen, Brücke obendrauf (Stifte in die Innenkanten), Klettgurte durch Brücke + Module.

## Mechanik
- Die beiden Boxen eines Moduls stehen **Rücken an Rücken**, der SG90 hängt dazwischen in einer Wiege (Welle nach oben, Ohren mit Kabelbindern).
- Jede Box hängt an **3 Punkten:** 2 passive Haken vorne (45°-Rampe unter den Einhängeleisten) + T-Lasche hinten, durch deren Auge der Bogen-Splint (3 × 3 mm) des Doppel-Arms läuft.
- **Servo 0°:** beide Boxen gehalten. **60°:** Box 2 frei. **120°:** Box 1 frei.
- **Abwurf:** Splint gibt die Lasche frei → Box kippt über die vorderen Haken (Rückseite sinkt, Lasche kommt aus dem Schlitz) → rutscht über die 45°-Rampen → fällt. Im Modell Schritt für Schritt geprüft (`scripts/check_rig_drohne.py`).

## Servo ansteuern
SG90 an einen freien Servo-/PWM-Ausgang der Drohne (ArduPilot/iNav: Servo-Ausgang auf Schalter; Betaflight: freier Motor-/LED-Pad per `resource`; oder ELRS-Empfänger mit PWM-Ausgang). Plus 5 V (BEC), GND.
3-Stufen-Schalter: **ZU ≈ 820 µs, Box 2 ≈ 1450 µs, Box 1 ≈ 2080 µs** (SG90 ≈ 10,6 µs/Grad, Startwinkel 30°). Dreht er falsch herum: Kanal umkehren.
4 Boxen: 2 Servos → 2 Kanäle.

## Box
- Kein Servo, kein Arm, keine Deckel-Ösen mehr. Dafür: **T-Lasche** (von innen durch den Deckelschlitz stecken, Fuß liegt unter dem Deckel).
- Antennendraht (~17 cm) läuft jetzt an der **Vorderkante** des Deckels (Clips) und in der Ecke vorne rechts nach unten.
- Antenne komplett innen, SMA-Stutzen in geschlossener Kappe; LED seitlich; Akkufach 1S bis 40 × 30 × 13 mm (1000–1200 mAh); Wandler-Halter; Crate-Gehäuse.
- Firmware: `firmware/box_drohne.ino` (nur LED-Status; Funk/Sensor aus eurem Mesh-Code). Ohne Servo hält der Akku etwas länger (~5 mA weniger).

## Einhängen
Servo auf 120° → Box mit der Vorderseite zuerst unter die Haken schieben → Rückseite hochschwenken, bis die T-Lasche im Rig steckt → zweite Box genauso → Servo auf ZU.

## Druckbar ohne Stützen
Alle Teile sind so ausgerichtet und geformt, dass keine Stützen nötig sind (euer Profil: Stützen aus):
- Überhänge mindestens 55° steil (oberes Crate-Band, Becherrand, Antennen-Clips, LED-Stützen, Einhängeleisten + Rig-Rampen).
- Übrig bleiben nur kurze Brücken: Oberkanten der Wandfenster (11 mm), LED-Fenster (6 mm), LED-Schiene (13,5 mm), Boden der Servo-Wiege (13 mm) – die druckt PLA frei.
- Geprüft: Slice mit Auto-Stützen ergibt bei Deckel, Becher, Klappe, Rig-Modul, Arm, Wiege und Brücke **0 g Stützen**; beim Unterteil nur unter den genannten Brücken.
- Servo-Wiege ist ein eigenes Teil (aufrecht gedruckt): 4 Stifte in die Rig-Platte + je ein Kabelbinder durch Platte und Säule.
- Der Schirmbecher-Boden liegt flach auf dem Bett (Verstärkung jetzt innen).
