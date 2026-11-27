# 3D-Druckteile

Alle Teile stehen parametrisch in [parts.scad](parts.scad) (OpenSCAD). STL-Dateien liegen nicht im Repo, weil sie sich bei jeder Maßänderung neu erzeugen lassen.

## Teileliste

| Teil (`part=`) | Menge | Wofür | Material | Druck | ca. Zeit |
|---|---|---|---|---|---|
| `case_bottom` | 5 | Knoten-Gehäuse (Bodenstation, Relais 1+2, Drohne, Ersatz) | PETG (PLA geht) | 0,2 mm, 3 Perimeter, 20 % Infill, ohne Stütze | 1,5 h |
| `case_lid` | 5 | Deckel mit Lippe, Lippe zeigt beim Druck nach oben | PETG | 0,2 mm, ohne Stütze | 0,5 h |
| `gondola` | 1 (+1 Reserve) | Ballon-Gondel, Ziel < 8 g | PLA oder LW-PLA | 0,2 mm, 2 Perimeter, 10 % Infill, Stütze nur für das Röhrchen | 0,7 h |
| `groundplane_hub` | 1 | SMA-Buchse + 4 Radials für die Bodenstation am Stativ | PETG | 0,2 mm, Stütze „nur Bauplatte“ | 0,4 h |
| `mast_adapter` | 3 | Gehäuse aufs Kamerastativ (1/4"-Mutter einpressen) | PETG | 0,2 mm, 40 % Infill | 0,7 h |
| `bike_mount` | 1 | Drohnen-Knoten an den Fahrradlenker | PETG | 0,2 mm, 40 % Infill, Mulde nach unten mit Stütze | 0,7 h |
| `tether_reel_half` | 2 | Haspel für die Fesselleine, 2 Hälften verkleben, M8-Achse | PLA | 0,2 mm, 20 % Infill | 2 × 0,8 h |

**Druckreihenfolge, wenn die Zeit knapp ist:** 2 × `case_bottom` + `case_lid` (für den Außentest an Tag 1) → `gondola` → `mast_adapter` → restliche Gehäuse → `groundplane_hub` → `bike_mount` → Haspel.
Die Haspel lässt sich zur Not durch ein Stück Holz ersetzen, ein Gehäuse durch eine Brotdose.

Gesamtbedarf grob 150 g Filament, ca. 14 h Druckzeit auf einem Drucker. Auf zwei Drucker aufteilen.

## Export

```bash
openscad -o case_bottom.stl      -D 'part="case_bottom"'      parts.scad
openscad -o case_lid.stl         -D 'part="case_lid"'         parts.scad
openscad -o gondola.stl          -D 'part="gondola"'          parts.scad
openscad -o groundplane_hub.stl  -D 'part="groundplane_hub"'  parts.scad
openscad -o mast_adapter.stl     -D 'part="mast_adapter"'     parts.scad
openscad -o bike_mount.stl       -D 'part="bike_mount"'       parts.scad
openscad -o tether_reel_half.stl -D 'part="tether_reel_half"' parts.scad
```

## Vor dem Druck anpassen (oben in `parts.scad`)

| Variable | Standard | Anpassen, wenn … |
|---|---|---|
| `in_l`, `in_w`, `in_h` | 58 × 38 × 22 mm | Akku oder Lochraster größer sind. Für ein ESP32 DevKit (ca. 52 × 28 mm + Stiftleisten) `in_h` auf ca. 28 erhöhen. |
| `usb_z` | 14 mm | der USB-C-Stecker des XIAO höher oder tiefer sitzt (Mitte des Steckers über dem Gehäuseboden messen). |
| `sma_d` | 6,8 mm | die SMA-Buchse nicht durchpasst. |
| `nut_af` | 11,2 mm | die 1/4"-Mutter zu locker oder zu stramm sitzt. |
| `tol` | 0,3 mm | der Deckel zu stramm oder zu locker sitzt. |

**Erst ein Gehäuse drucken, Platine und Akku einlegen, Maße prüfen, dann die übrigen vier drucken.**

## Montagehinweise

- **Gehäuse:** Akku flach auf den Boden (Klebepad), Lochraster mit XIAO und CC1101 darüber. USB-C muss am Ausschnitt anliegen, damit im Gehäuse geflasht und geladen werden kann. Die Antenne kommt entweder über die SMA-Buchse in der Stirnseite oder als Draht durch das Loch im Deckel nach oben.
- **Gondel:** Akku unten, Platine darüber, mit zwei Kabelbindern durch die Seitenschlitze festzurren. Unterer Dipol-Arm durch das Röhrchen nach unten, oberer Arm an einer der vier Aufhängeschnüre nach oben. Schnüre durch die Eck-Ösen, oben zu einem Punkt verknoten.
- **Groundplane-Nabe:** Buchse von oben durchstecken, mit der Mutter von unten kontern. Die vier Radials (8,6 cm, 1–1,5-mm-Draht) durch die Schräglöcher stecken und unten an Mutter bzw. Lötfahne der Buchse löten. Strahler (8,2 cm) in den Mittelpin.
- **Mast-Adapter:** Mutter mit dem Lötkolben (ca. 200 °C) in die Sechskant-Tasche drücken. Gehäuse mit Klettband durch die zwei Schlitze festmachen.
- **Haspel:** Beide Hälften mit den Naben aneinander kleben (Sekundenkleber), M8-Schraube als Achse, Schnur durch das Ankerloch fädeln und verknoten.

## Nicht geprüft

Die Geometrie ist am Schreibtisch entworfen und noch nicht gedruckt. Vor dem Serienmaß gilt: ein Teil drucken, nachmessen, Parameter anpassen.
