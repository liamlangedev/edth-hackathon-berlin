# Sensor-Box FINAL + modulares Drohnen-Rig

Eine Box-Version für 2 oder 4 Boxen. Gedruckt mit euren schnellen Einstellungen (MK4 0,6, 0,32 mm, 2 Wände, 10 % Grid).

| Druckdatei | Inhalt | Zeit / Filament |
|---|---|---|
| gcode/Box_final_MK4_06.bgcode | 1 komplette Box (Unterteil, Deckel, Schirmbecher, Klappe, Arm) | 1 h 45 min, 69 g |
| gcode/Rig_Modul_MK4_06.bgcode | 1 Rig-Modul (für 2 Boxen) | 1 h 0 min, 39 g |
| gcode/Rig_Modul_plus_Bruecke_MK4_06.bgcode | 1 Modul + Brücke | 1 h 17 min, 50 g |

**2 Boxen:** 2 × Box + 1 × Modul → ca. 285 g.
**4 Boxen:** 4 × Box + 1 × Modul + 1 × Modul mit Brücke → ca. 470 g. Das zweite Modul wird um 180° gedreht danebengelegt (Antennenseiten zeigen nach außen), die Brücke kommt obendrauf, ihre 4 Stifte stecken in den Innenkanten beider Module. Klettgurte laufen durch die Schlitze von Brücke und Modulen gemeinsam. 4 Boxen gesamt ca. 580 g.

## Änderungen nach dem Testdruck
- **Army-Crate-Gehäuse:** Eckschutz über die volle Höhe (2 mm, schützt auch die Deckelecken), umlaufende Bänder unten und oben, senkrechte Rippen (1,5 mm). Außenmaß 107 × 71 × 34 mm. Rig-Führungen entsprechend weiter.
- **Schirmfach:** jetzt ein eigener **Schirmbecher**, der aufrecht ohne Überhang gedruckt wird (Rand mit 45°-Schräge). Der Deckel hat nur noch eine Öffnung. Becher von innen in die Öffnung stecken, dann Deckel aufsetzen; der Rand hält ihn gegen den Zug des Schirms.
- **Klappe:** 1,6 mm statt 1,2 mm, durchgehende Rastleisten.
- **Deckel-Rastung:** 4 federnde **Schnapphaken**, die in Fenster in der Wand einrasten (vorher kleine Noppen). Öffnen: Haken durch die Fenster mit einem Schraubendreher eindrücken.
- **Antenne komplett innen, keine Öffnung nach außen:** Der SMA-Stutzen des CC1101 steckt in einer außen geschlossenen Kappe (1 mm Haut), Schlitz von oben → Modul senkrecht einsetzen. Zwei Rastnasen je Seite halten das Modul. Wer die SMA-Buchse ablötet, braucht die Kappe nicht, sie stört aber auch nicht.
- **Antenne innen (Kupferdraht):** ca. 16,5–17 cm Draht (λ/4 für 433 MHz) direkt am Antennenpad des CC1101 anlöten. Verlauf in Clips: am Boden nach hinten → hintere linke Ecke hoch → am Deckel entlang der Rückkante → hintere rechte Ecke runter. Nicht aufwickeln! Erst ca. 17 cm lassen, bei Bedarf kürzen.
- **Auslöser verstärkt:** Bogen-Splint 3 × 3 mm statt 2 × 2 mm, Speiche ebenfalls 3 mm, Deckel-Ösen, Deckelschlitz und Rig-Lasche entsprechend größer.
- **Servokabel:** Kabeltunnel unter beiden Servo-Stützen, Rahmen an beiden Servo-Enden offen, 2 zusätzliche Kabelbinder-Ösen neben dem Servo.
- **Kontroll-LED (KY-009):** **senkrecht an der linken Seitenwand** vorne in einer Schiene (von oben einschieben, LED zur Wand, Stiftleiste nach hinten), leuchtet durch ein Seitenfenster.
- **Akkufach:** 1S-LiPo bis 40 × 30 × 13 mm (1000–1200 mAh, ca. 9–11 h Laufzeit im Dauerbetrieb). Akku liegt auf Rippen, ein Kabelbinder läuft darunter durch und längs um den Akku.
- **Spannungswandler:** Halter für einen kleinen Step-Down/Step-Up bis 18 × 12 mm (z. B. Mini-360) vor dem Akkufach. 3S-Akkus passen nicht (zu groß, Servo braucht 5 V).

## Box zusammenbauen
1. Servo von oben einsetzen, Kabel durch den Tunnel, Laschen mit Kabelbindern sichern.
2. ESP32, CC1101 (Stifte oben), KY-038, LiPo in die Rahmen. LED-Platine in die Schiene schieben.
3. Antennendraht anlöten und in die Clips drücken (Deckelteil erst beim Schließen einclipsen).
4. Servo auf AUF (90°), Arm aufstecken.
5. Schirmbecher von innen in den Deckel, Schirm rein, Klappe drauf, Deckel einrasten.

## Aufhängung: 3 Punkte
- **2 passive Haken** am Rig (vorne und links, gegenüber dem Servo) greifen unter **2 Einhängeleisten** am Unterteil (Keil, Unterseite 45°). Die Last geht direkt ins Unterteil.
- **1 aktiver Punkt:** Rig-Lasche + Bogen-Splint (3 × 3 mm) hinten rechts.
- **Auslösen:** Servo auf AUF → Splint gibt die Lasche frei → Box kippt über die Haken (bis ca. 7°, Servo-Seite sinkt ~9 mm, Lasche ist raus) → rutscht über die 45°-Rampen nach innen-unten ab → fällt frei. Im Modell Schritt für Schritt geprüft (`scripts/release_sim.py`).
- **Einhängen:** Servo auf AUF → Box schräg halten, vorne-links zuerst unter die Haken → Servo-Seite hochschwenken, bis die Lasche im Deckelschlitz sitzt → Servo auf ZU.
- Führungen hinten/rechts haben 6 mm Luft (Platz zum Abrutschen), vorne links keine Noppe (Kippachse).

## Firmware
`firmware/box_final.ino`: Servo GPIO 13, LED R/G/B an GPIO 25/26/27. Blau = hängt am Rig, Rot = löst aus, grüner Blitz alle 2 s = läuft.

## Geprüft im Modell
Box: keine Kollisionen, Arm dreht frei, Haken sitzen im Fenster und halten, Becher hält, Servo und LED lassen sich von oben einsetzen. Antennendraht ≥ 25 mm vom LiPo, ≥ 12 mm vom ESP32 (am Servo nur 3,5 mm, in der hinteren rechten Ecke).
Rig: 2er und 4er ohne Kollision, jede Box hält einzeln und fällt einzeln frei, Brückenstifte fixieren die Module.
