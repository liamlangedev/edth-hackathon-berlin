# DART v7 – Final Print

Nase unten = Fallrichtung. Länge 358 mm + 80 mm Stange (abgerundet), Rumpf Ø 56 mm, Finnen-Spannweite 166 mm.
Alles gesteckt oder eingerastet, es gibt keine Schrauben. Alle Teile passen auf das MK4/MK4S-Bett (250 × 210 mm).

## Zuerst: Passungstest (5 Minuten)
`12_passungstest_verzahnung` drucken (0,1 mm Schicht) und die drei Naben auf einen SG90 stecken.
Markierung: 1 Strich = 0,05 mm Spiel, 2 Striche = 0,10 mm, 3 Striche = 0,15 mm.
Nimm die Nabe, die stramm sitzt, aber ohne Gewalt aufgeht:
- 2 Striche → Standarddateien 07 und 08
- 1 oder 3 Striche → die Dateien `alt_07_…` und `alt_08_…` mit dem passenden Spielwert

## Druckteile (PLA)
| Nr | Datei | Anz. | Druck |
|---|---|---|---|
| 1 | 01_nase_mit_stange | 1 | Zapfen auf dem Bett, Stange nach oben, 100 % Infill |
| 2 | 02_elektronik_bucht | 1 | stehend |
| 3 | 03_elektronik_schlitten | 1 | Platte auf dem Bett |
| 4 | 04_heck_finnen_kern | 1 | stehend, Kern oben |
| 5 | 05_sicherungskeil_klappenservo | 1 | Kragen auf dem Bett |
| 6 | 06_sicherungskeil_ausloeseservo | 1 | stehend |
| 7 | 07_steuerklappe | 2 | auf der Seite, 0,1 mm Schicht |
| 8 | 08_ausloese_scheibe | 1 | Scheibe auf dem Bett |
| 9 | 09_schirmhaube | 1 | kopfüber |
| 10 | 10_ballon_kupplung | 1 | flach |
| 11 | 11_klappenlager | 2 | flach, 100 % Infill |
| 12 | 12_passungstest_verzahnung | 1 | zuerst drucken |
`ref_…` und `asm_…` sind nur Platzhalter oder Ansichten und werden nicht gedruckt. `00_zusammenbau_…` dient nur zur Ansicht.

## Kaufteile
3 × SG90 (25 Zähne), ESP32-DevKit, CC1101-Modul 433 MHz, Elko 4700 µF/16 V, USB-C-Kabel mit 90°-Stecker,
17,3 cm Draht als Antenne, ca. 130 g Ballast (Bleischrot oder Stahlkugeln + Heißkleber), optional Stahlstift Ø 3 × 75 mm.
Optional später: Fallschirm ca. 68 cm Ø und Druckfeder ca. Ø 30 × 25 mm.

## Montage (Reihenfolge wichtig)
1. Ballast und optional Stahlstift in die Nase, mit Heißkleber fixieren.
2. Alle drei Servos per Kabel auf 90° (Mitte) fahren.
3. Heck: **Servo Y** von innen in die 90°-Tasche, Welle nach außen durchs Loch schieben, bis die Laschen anliegen.
4. **Servo X** genauso in die 0°-Tasche. Er blockiert Servo Y.
5. **Servo R** (Auslösung) in die 225°-Tasche.
6. **Keil 6** von unten hinter Servo R schieben, bis er oben anschlägt.
7. **Keil 5** von oben durch die Öffnung im Schirmfach-Boden stecken. Der Kragen liegt auf dem Boden auf.
8. Klappen auf Servo X und Y stecken, dann jeweils **Klappenlager 11** von oben über die Nut der Nabe drücken (rastet ein), Stifte in die Löcher im Bock.
9. Ausloese-Scheibe auf Servo R stecken (Zapfen zeigt nach oben = 0°).
10. Elektronik auf den Schlitten, Schlitten von unten in die Bucht schieben.
11. Bucht auf das Heck rasten, Nase unten aufrasten. Antenne durch das Loch im Boden und in der Haube nach oben führen.
12. Haube aufsetzen (Lasche über den Zapfen), Ballon-Kupplung einhängen, Ballonseil durch die Öse oben auf der Haube.
Zerlegen: Haube ab, Keil 5 nach oben ziehen, Rastnasen durch die Fenster drücken.

## Funktion
| Ausloese-Servo | Wirkung |
|---|---|
| 0° | alles verriegelt |
| 60° | Ballon frei, Haube bleibt drauf |
| 120° | Haube frei (Fallschirm, wenn eingebaut) |
Ohne Fallschirm reicht 0° → 60°. Die Haube bleibt dann drauf.
Steuerklappen: ±40° frei beweglich (geprüft), sinnvoller Bereich ±20–25°.
**Wichtig:** Den Servo-Nullpunkt im Code so setzen, dass 0° der Zapfen-oben-Stellung entspricht und der Servo zum Auslösen Richtung Ballon-Ausgang dreht (siehe Bilder).

## Verkabelung
Klappe X → GPIO 13, Klappe Y → GPIO 14, Auslösung → GPIO 27; Servo + an 5V/VIN, − an GND.
Elko parallel zu 5V/GND (Polung!). CC1101: SCK 18, MISO 19, MOSI 23, CSN 5, GDO0 4, VCC **3,3 V**.
USB-C-Netzteil mit mindestens 2 A verwenden.

## Stabilität
Ohne Ballast ca. 313 g, Schwerpunkt 207 mm ab Nasenspitze. Druckpunkt 212 mm.
→ **ca. 130 g Ballast in die Nase.** Dann liegt der Schwerpunkt bei 156 mm (1 Kaliber Reserve), Gesamtgewicht ca. 440 g.
Nach dem Bau auswiegen: Der Balancierpunkt muss höchstens 156 mm hinter der Nasenspitze liegen (ohne Stange gemessen).
Ohne Fallschirm schlägt der Drop sehr schnell auf. Die Stange ist dann wahrscheinlich ein Verschleißteil.
