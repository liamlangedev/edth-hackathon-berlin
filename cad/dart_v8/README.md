# DART v8: Drop mit Ballon-Abwurf, Fallschirm-Haube, Sound und RGB-LED

**Neu gegenüber v7:** Die Steuerklappen sind komplett entfernt, dazu die zwei Klappen-Servos, die Klappenlager und der zugehörige Keil.
Es gibt jetzt vier volle, zentrische Finnen, und die Rumpfwand ist dort geschlossen.
Hinzugekommen sind das Mikrofonmodul **KY-038 Big Sound** und das **KY-009 SMD-RGB-LED**-Modul auf dem Elektronik-Schlitten,
dazu ein Schallgitter und ein Lichtfenster in der Elektronik-Bucht.

Nase unten = Fallrichtung. Länge 358 mm + 80 mm Stange (abgerundet), Rumpf Ø 56 mm, Finnen-Spannweite 166 mm.
Alles gesteckt oder eingerastet, es gibt keine Schrauben.

## Druckteile (PLA, MK4/MK4S)
| Nr | Datei | Anz. | Druck |
|---|---|---|---|
| 01 | 01_nase_mit_stange | 1 | Zapfen auf dem Bett, Stange nach oben, 100 % Infill |
| 02 | 02_elektronik_bucht | 1 | stehend |
| 03 | 03_elektronik_schlitten | 1 | stehend, kleine Stützen unter den unteren Anschlägen |
| 04 | 04_heck_finnen_kern | 1 | stehend, Kern oben |
| 05 | 05_sicherungskeil_ausloeseservo | 1 | flach |
| 06 | 06_ausloese_scheibe | 1 | Scheibe auf dem Bett, Zapfen nach oben, 0,1 mm Schicht |
| 07 | 07_schirmhaube | 1 | kopfüber |
| 08 | 08_ballon_kupplung | 1 | flach |
| 09 | 09_passungstest_verzahnung | 1 | **zuerst drucken** |

**Fertige Druckplatten:** `00_platte_1_v8.stl` (Heck + Kleinteile, max. 126 mm hoch) und `00_platte_2_v8.stl`
(Nase, Bucht, Haube, Schlitten, max. 170 mm hoch). Beide passen ins MK4-Bett (250 × 210 mm, 5 mm Rand, mindestens 10 mm Abstand).
Die Draufsichten mit Nummern sind `00_platte_1_v8.png` und `00_platte_2_v8.png`.
`00_alle_einzelteile_v8.stl` zeigt beide Platten nebeneinander und dient nur zur Ansicht.

**Passungstest:** 1 Strich = 0,05 mm Spiel, 2 Striche = 0,10 mm, 3 Striche = 0,15 mm. Nimm die Nabe, die stramm auf den SG90 passt.
Bei 2 Strichen nimmst du `06_ausloese_scheibe`, sonst `alt_06_ausloese_scheibe_spiel_0.05` oder `_0.15`.

`ref_…` sind Platzhalter für Kaufteile und werden **nicht gedruckt**.

## Kaufteile
1 × SG90 (25 Zähne), ESP32-DevKit, CC1101-Modul 433 MHz, Elko 4700 µF/16 V, KY-038 Big-Sound-Modul, KY-009 SMD-RGB-LED-Modul,
3 Widerstände für die LED (Rot 180 Ω, Grün 100 Ω, Blau 100 Ω; das Modul hat **keine** eingebauten Vorwiderstände),
USB-C-Kabel mit 90°-Stecker, 17,3 cm Draht als Antenne, ca. **105 g Ballast**, optional Stahlstift Ø 3 × 75 mm.
Optional: Fallschirm ca. 65 cm Ø und Druckfeder ca. Ø 30 × 25 mm.

## Montage
1. Ballast und optional Stahlstift in die Nase, mit Heißkleber fixieren.
2. Servo auf 90° (Mitte) fahren, von innen in die 225°-Tasche im Heck schieben, bis die Laschen anliegen.
3. Keil 05 von unten hinter den Servo schieben, bis er oben anschlägt.
4. Ausloese-Scheibe 06 aufstecken (Zapfen oben = 0°).
5. Platinen auf den Schlitten stecken: ESP32 (Bauteile zur Platte), CC1101 hinten, Elko in die Klemmen.
   **KY-038** vorne über dem ESP32 einschieben, Mikrofon nach außen, Stiftleiste oben.
   **KY-009** hinten oben einschieben, LED nach außen.
6. Schlitten von unten in die Bucht schieben. Das Mikrofon sitzt dann vor dem Schallgitter, die LED vor dem Lichtfenster.
7. Bucht auf das Heck rasten, Nase unten aufrasten. Antenne durch den Boden des Schirmfachs und die Haube nach oben führen.
8. Haube aufsetzen (Lasche über den Zapfen), Ballon-Kupplung einhängen, Ballonseil durch die Öse oben.

## Auslösung
| Servo | Wirkung |
|---|---|
| 0° | alles verriegelt |
| 60° | Ballon frei, Haube bleibt |
| 120° | Haube frei (Fallschirm, falls eingebaut) |

## Verkabelung
| Teil | ESP32 |
|---|---|
| Ausloese-Servo Signal | GPIO 27 (+ an 5V/VIN, − an GND) |
| Elko 4700 µF | parallel zu 5V/GND, **Polung beachten** |
| CC1101 SCK / MISO / MOSI / CSN / GDO0 | 18 / 19 / 23 / 5 / 4, VCC an **3,3 V** |
| KY-038 A0 / D0 / + / G | GPIO 34 / GPIO 33 / 3,3 V / GND |
| KY-009 R / G / B / − | GPIO 25 / 26 / 32 über 180 Ω / 100 Ω / 100 Ω, − an GND |

Bei manchen KY-009 sind R und G vertauscht beschriftet. Teste das einmal kurz.
USB-C-Netzteil mit mindestens 2 A verwenden.

## Stabilität
Ohne Ballast ca. 295 g, Schwerpunkt 200 mm ab Nasenspitze. Druckpunkt 212 mm.
→ **ca. 105 g Ballast** für 1 Kaliber Reserve (Gesamtgewicht ca. 400 g). Nach dem Bau auswiegen: Balancierpunkt höchstens 156 mm hinter der Spitze.

## Fusion 360
- **Einzelteile:** Die Dateien in `step/` lassen sich direkt in Fusion öffnen (Datei → Öffnen oder Hochladen). Jede Datei ist ein gültiger Volumenkörper in mm.
  Sie wurden aus den Druck-Netzen erzeugt und sind daher **facettiert**: Ebene Flächen sind zusammengefasst, Rundungen bestehen aus vielen kleinen Flächen.
  Für Änderungen in Fusion zuerst „Netz in BRep umwandeln" bzw. Flächen vereinfachen, oder die Maße direkt neu skizzieren.
- **Ganzer Zusammenbau:** Fusion → Dienstprogramme → Add-Ins → Skripte und Zusatzmodule → „+" → Ordner `fusion/fusion_import` wählen → Ausführen.
  Das Skript legt ein neues Design an und importiert alle Teile aus `step/` als einzelne Komponenten in Einbaulage.
  Die Kaufteile landen hell und halbtransparent in „Kaufteile (Referenz)", der Passungstest ist ausgeblendet.
  Der Ordner `step/` muss dafür neben `fusion/` liegen, sonst fragt das Skript nach dem Ordner.

## Druckfertige Dateien (MK4S, 0,6-mm-Düse)
Im Ordner `gcode_MK4S_06/` (Binär-G-Code, PrusaSlicer 2.7.2, Basis: eure MK4S-0,6-Einstellungen, PLA 220/60 °C):
| Datei | Inhalt | Zeit | Filament |
|---|---|---|---|
| 09_passungstest_MK4S_06.bgcode | Passungstest, 0,2 mm, 100 % | ca. 5 min | 1 g |
| platte_1_MK4S_06.bgcode | Heck mit Finnen, Keil, Auslöse-Scheibe, Ballon-Kupplung, Passungstest | ca. 3 h 35 min | ca. 104 g |
| platte_2_MK4S_06.bgcode | Nase mit Stange, Elektronik-Bucht, Schirmhaube, Schlitten | ca. 5 h | ca. 144 g |
Einstellungen: 0,2 mm Schicht, 3 Wände, 20 % Gyroid, Brim 6 mm (Platte 1) bzw. 8 mm (Platte 2), ohne Stützen.
Schienen im Heck haben 45°-Fasen. Der Schirmfach-Boden (Ø 47 mm) wird als Brücke gedruckt, eine leicht hängende Unterseite ist innen unkritisch.
Hinweis: Die Zahnung (25 Zähne, Ø 4,8 mm) ist mit der 0,6er Düse nur grob druckbar. Die Auslöse-Scheibe am besten zusätzlich mit 0,4er Düse drucken und vergleichen.
Änderung gegenüber dem ersten v8-Stand: Die Seil-Öse sitzt jetzt seitlich bündig am Haubendeckel, damit die Haube kopfüber flach aufliegt.

## Aufteilung auf zwei Drucker (Stand nach Passungstest)
Passungstest: Die Nabe mit **3 Strichen (0,15 mm Spiel)** passt, gedruckt mit 0,6er Düse. Deshalb wird die Auslöse-Scheibe in der Variante 0,15 verwendet.
| Datei (Ordner `gcode_2_drucker/`) | Drucker | Teile | Zeit | Filament |
|---|---|---|---|---|
| DART_v8_Drucker_04_feine_Teile.bgcode | MK4S HF 0,4 (eure Einstellungen aus der alten Heck-Datei) | Heck mit Finnen, Schlitten, Keil, Ballon-Kupplung, Reserve-Scheibe 0,15 | ca. 3 h 25 min | ca. 119 g |
| DART_v8_Drucker_06_grobe_Teile.bgcode | MK4S 0,6 | Nase mit Stange, Elektronik-Bucht, Schirmhaube, **Auslöse-Scheibe 0,15** | ca. 4 h 14 min | ca. 129 g |
Die Auslöse-Scheibe zuerst vom 0,6er nehmen, denn mit dieser Düse wurde die Passung getestet. Die Scheibe vom 0,4er ist Reserve und sitzt eventuell etwas lockerer.
Beide Platten: 0,2 mm Schicht, 3 Wände, 20 % Gyroid, keine Stützen, Brim 6 mm (0,4er) bzw. 8 mm (0,6er).
