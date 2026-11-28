# Sensor-Box v2 – mit Brenndraht-Auslösung

Wie v1 (103 × 67 × 13 mm, ca. 62 g), plus Brennfenster zum Abtrennen vom Ballon. Kein Servo.

## Druck
`gcode/Sensor_Box_v2_Brenndraht_MK4S_06.bgcode`: MK4S mit 0,6er Düse, ca. 1 h, 33 g PLA, beide Teile auf einer Platte.

## Was neu ist
- **Brennfenster** in der vorderen Ecke: Schacht durch die ganze Box, von der Elektronik durch eine Wand getrennt. Unten ein Steg.
- **Ballonleine** (Nylon oder Angelschnur, keine Naturfaser): von oben in den Schacht, unter dem Steg durch, wieder hoch und oben verknoten. Das ergibt eine Schlaufe.
- **Heizdraht** (Nichrom 0,2 mm, ca. 6 cm): Die Enden gehen durch die zwei Löcher in der Schachtwand, im Schacht liegt er als Schlaufe 3 mm über dem Steg locker um die Leine. Tipp: In den Wandlöchern Kupferlitze anlöten oder ancrimpen, frei im Schacht nur Nichrom. So bleibt das PLA kühl.
- **MOSFET-Tasche** neben dem Schacht (Logic-Level, z. B. AO3400-Modul oder IRLZ44N liegend).
- **Antenne** kommt direkt am CC1101 aus der vorderen Stirnseite (Öffnung Ø 7 mm, passt für SMA-Buchse, Spiralantenne oder Draht). Die alte Öffnung hinten entfällt.

## Schaltung
LiPo + → Heizdraht → MOSFET Drain; Source → GND; Gate ← GPIO 27 über 100 Ω, 10 kΩ von Gate nach GND.
Mit ca. 2 Ω Heizdraht fließen ca. 1,8 A für 2–3 s. Das schafft ein 500-mAh-LiPo problemlos.
Code: `firmware/brenndraht.ino` (Befehle ARM → CUT, über USB testen; im Flug denselben Ablauf per CC1101 auslösen).

## Sicherheit
- Vor dem ersten Flug am Boden testen: Brennzeit so kurz wie möglich, die Leine muss sicher durch.
- Nur mit Helium, nicht mit Wasserstoff.
- Heizdraht nie dauerhaft an. Der Code schaltet nach der Brennzeit immer ab, und der 10-kΩ-Pulldown verhindert ein Auslösen beim Start.
