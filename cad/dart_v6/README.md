# DART v6 – Drop mit Ballon-Abwurf, Fallschirm und Steuerklappen

Nase unten = Fallrichtung. Länge 358 mm (ohne Stange), Rumpf Ø 56 mm, Finnen-Spannweite 166 mm.
Alle Teile sind gesteckt, es gibt keine Schrauben.

## Druckteile (PLA, MK4/MK4S, Bett 250 × 210 mm)
| Nr | Datei | Anzahl | Hinweis zum Druck |
|---|---|---|---|
| 1 | 01_nase_mit_stange | 1 | Zapfen auf dem Bett, Stange nach oben, 100 % Infill für die Stange |
| 2 | 02_elektronik_bucht | 1 | stehend |
| 3 | 03_elektronik_schlitten | 1 | liegend (Platte auf dem Bett) |
| 4 | 04_heck_finnen_kern | 1 | stehend, Kern oben |
| 5 | 05_sicherungskeil_klappenservo | 1 | |
| 6 | 06_sicherungskeil_ausloeseservo | 1 | |
| 7 | 07_steuerklappe | 2 | auf der Seite, 0,1 mm Schicht für die Verzahnung |
| 8 | 08_ausloese_scheibe | 1 | Scheibe auf dem Bett, Zapfen nach oben |
| 9 | 09_schirmhaube | 1 | kopfüber (Deckel auf dem Bett) |
| 10 | 10_ballon_kupplung | 1 | flach |

Die Dateien mit `ref_` sind Platzhalter für Kaufteile und werden **nicht gedruckt**.
Die beiden 00_zusammenbau-Dateien dienen nur zur Ansicht.

## Kaufteile
3 × SG90 (25 Zähne), ESP32-DevKit (ca. 55 × 28 mm), CC1101-Modul 433 MHz, Elko 4700 µF / 16 V (Ø 16 × 32 mm),
USB-C-Kabel mit 90°-Winkelstecker, Draht 17,3 cm (λ/4-Antenne), weiche Druckfeder ca. Ø 20 × 25 mm,
Fallschirm ca. 67 cm Ø (ergibt rund 5 m/s), Ballast ca. 125 g (Bleischrot oder Stahlkugeln + Heißkleber),
optional Stahlstift Ø 3 × 75 mm in die Stange.

## Steckverbindungen
Nase→Bucht und Bucht→Heck: Zapfen 15 mm, 0,2 mm Spiel, je 3 Rastzungen, die in Fenster einschnappen.
Lösen: die drei Nasen durch die Fenster eindrücken. Haube→Heck: Schiebesitz, gehalten nur von der Auslöse-Scheibe.

## Auslösung (ein Servo, Ausloese-Servo bei 225°)
| Servo-Winkel | Wirkung |
|---|---|
| 0° | alles verriegelt (Ballon hält den Drop) |
| 60° | Ballon-Kupplung frei, **Ballon weg**, Haube bleibt gesperrt |
| 120° | Haube frei, Feder drückt **Fallschirm** raus |
Der Zapfen der Scheibe läuft in zwei J-Schlitzen (Ballon 0–60°, Haube 0–120°). Die Zuglast wirkt radial, deshalb braucht der Servo kaum Kraft.
Das Ballonseil läuft von der Kupplung durch die Öse auf der Haube nach oben.

## Montage
1. Ballast + optional Stahlstift in die Nase, mit Heißkleber fixieren.
2. Klappen-Servo Y einschieben (Welle durch die Wand), dann Klappen-Servo X, dann Keil 5 von unten einschieben.
3. Ausloese-Servo einschieben, Keil 6 einschieben. Servos auf Mitte stellen, dann Klappen und Scheibe aufstecken.
4. Elektronik auf den Schlitten stecken, Schlitten von **unten** in die Bucht schieben (oben stoppt die Schulter).
5. Bucht auf das Heck rasten, Nase unten aufrasten. Antenne durch die Mitte nach oben führen.
6. Schirm mit Feder in den Kern, Haube aufsetzen, Lasche über den Zapfen, Ballon-Kupplung einhängen.

## Verkabelung (Vorschlag)
| Teil | ESP32 |
|---|---|
| Servo Klappe X (Signal) | GPIO 13 |
| Servo Klappe Y (Signal) | GPIO 14 |
| Servo Auslösung (Signal) | GPIO 27 |
| Servos + / − | 5V (VIN) / GND |
| Elko 4700 µF | parallel zu 5V/GND, **Polung beachten** |
| CC1101 SCK/MISO/MOSI/CSN/GDO0 | 18 / 19 / 23 / 5 / 4 |
| CC1101 VCC | **3,3 V** (nicht 5 V) |
USB-C-Netzteil mit mindestens 2 A, sonst gibt es Resets, wenn die Servos anlaufen.

## Stabilität (Barrowman, Nase voraus)
Masse ohne Ballast ca. 306 g, Schwerpunkt 206 mm ab Spitze. Druckpunkt 212 mm.
Für 1 Kaliber Stabilitätsreserve braucht es **ca. 125 g Ballast** (Schwerpunkt dann 156 mm). Gesamt ca. 430 g.
Die Kammer fasst bis ca. 160 g Stahl oder 230 g Blei. Den Schwerpunkt nach dem Bau auswiegen (Balancierpunkt ≤ 156 mm ab Spitze).
