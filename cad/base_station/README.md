# Base Station: Gehäuse + Mast/Stativ-Halter

Für: TTGO/Wemos **ESP32 (ESP-WROOM-32) mit 18650-Akkuhalter und 0,96"-OLED** (angenommen 113 × 29 × 17 mm), **CC1101 433 MHz (E07, SMA)**, **Kondensator 4700 µF/16 V** (bis Ø 16 × 30 mm).

| Datei | Inhalt | Zeit / Filament |
|---|---|---|
| gcode/MK4S_06_Base_Station.bgcode | Gehäuse, Frontdeckel, Halter (eine Platte) | 2 h 14 min, 100 g |
| gcode/MK4S_HF04_Base_Station.bgcode | dasselbe für 0,4er Düse | 2 h 06 min, 84 g |
| 3mf/Base_Station_MK4S_06.3mf, Base_Station_MK4S_HF04.3mf | PrusaSlicer-Projekte | |

Gehäuse außen 73 × 127 × 28 mm, Crate-Stil. Druck ohne Stützen (Gehäuse Rückwand aufs Bett, Deckel Front aufs Bett, Halter flach).

## Aufbau
- **Senkrecht**, Antenne oben. Board liegt mit dem 18650-Halter auf der Rückwand (Führungen + Anschlag oben), **USB und Schalter zeigen nach unten** (Öffnung 25 × 14 mm in der Bodenwand).
- **OLED-Fenster** 26 × 32 mm im Frontdeckel. Lage angenommen (Display etwa mittig auf dem Board) → bitte prüfen, ich verschiebe es sonst.
- **CC1101** steht senkrecht neben dem Board: unteres Ende im U-Schlitz, **SMA durch die 3 mm verstärkte Deckwand, Antennenmutter klemmt das Modul.** Einsetzen: SMA zuerst schräg ins Loch, dann unteres Ende in den Schlitz schwenken.
- **Kondensator** liegt in einer Wiege unter dem CC1101, mit Kabelbinder.
- **Frontdeckel** rastet mit 4 Schnapphaken in Wandfenster (öffnen: Haken durch die Fenster eindrücken).
- Leere Luft über dem Board: mit etwas Schaumstoff unterlegen, damit nichts klappert.

## Halter
- Wird mit **4 Kabelbindern** (je durch die Schlitzpaare in Rückwand + Halter) an das Gehäuse gebunden.
- **V-Nut** für Stangen Ø 15–40 mm, **2 × 2 Schlitze für 25-mm-Klettband** um die Stange.
- **1/4"-20-Stativgewinde** unten: Standard-1/4"-Mutter (SW 11,1 mm) seitlich in die Tasche schieben → passt auf jedes Fotostativ.

## Tipp Reichweite
Die Base Station ist das Gegenstück zu allen Boxen: so hoch wie möglich montieren (Mast/Stativ ganz ausgefahren), Antenne senkrecht.
Mit einem SMA-Verlängerungskabel kann die Antenne noch höher als das Gehäuse sitzen.
