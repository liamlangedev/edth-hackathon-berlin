# Sensor-Drop Mini: 2 Boxen an einer kleinen Drohne

Für kleine Drohnen (ab ca. 5 Zoll). **Ein SG90 sitzt im Rig und wirft beide Boxen nacheinander ab.** Die Boxen enthalten keinen Servo mehr, nur Elektronik und eine T-Lasche.

| | Maße | Gewicht |
|---|---|---|
| Mini-Box | 73 × 49 × 17 mm | ca. 48 g (15 g Druck + 33 g Elektronik) |
| Rig inkl. SG90 und Arm | 79 × 122 × 35 mm | ca. 33 g |
| **gesamt mit 2 Boxen + Klett** | | **ca. 135 g** |

Zum Vergleich: große Box v3 ca. 107 g pro Stück, 4er-Rig gesamt ca. 500 g.

## Wie es funktioniert
Jede Box hat oben eine T-Lasche mit Auge. Der Servo im Rig trägt einen Arm mit zwei Bogen-Splinten:
- **0°:** beide Splinte stecken in den Laschen, beide Boxen hängen.
- **+60°:** der kurze Splint (Box A) ist raus → **Box A fällt**. Der lange Splint hält Box B weiter.
- **+120°:** auch der lange Splint ist raus → **Box B fällt**.

Geprüft im Modell: genau diese Reihenfolge, beide Boxen fallen kollisionsfrei, der Arm streift weder Rig noch Laschen, keine Kollisionen in der Box.

## Servo ansteuern (keine Elektronik im Rig)
SG90 an einen freien Servo-/PWM-Ausgang der Drohne:
- **ArduPilot/iNav:** Servo-Ausgang auf einen Schalter am Sender legen.
- **Betaflight:** freien Motor-/LED-Pad per `resource` als Servo, oder **ELRS-Empfänger mit PWM-Ausgang** direkt.
- Plus an 5 V (BEC), Minus an GND.
- Pulsbreiten (SG90 ca. 10,6 µs pro Grad): **ZU ≈ 820 µs, Box A ≈ 1450 µs, Box B ≈ 2080 µs.** Am besten ein 3-Stufen-Schalter am Sender mit diesen Endpunkten.
- Falls der Servo andersherum dreht: im Flugcontroller/Sender den Kanal umkehren.

## Teile und Druck (MK4 0,6, schnelle Einstellungen: 0,32 mm, 2 Wände, 10 % Grid)
| Datei | Inhalt | Zeit |
|---|---|---|
| gcode/Mini_2_Boxen_MK4_06.bgcode | 2 Unterteile, 2 Deckel, 2 T-Laschen | 52 min, 38 g |
| gcode/Mini_Rig_MK4_06.bgcode | Rig + Doppel-Arm | 52 min, 26 g |

## Zusammenbau
**Box:**
1. ESP32 **ohne Stiftleisten** (Kabel direkt anlöten), sonst passt die Höhe nicht. LiPo mit Doppelklebeband auf das Blech des ESP32.
2. CC1101 umgedreht (Stifte oben), SMA durch die Wand, Antenne außen festschrauben → klemmt das Modul.
3. T-Lasche von innen durch den Deckelschlitz stecken, Deckel aufrasten. Der Fuß der Lasche liegt unter dem Deckel.

**Rig:**
1. SG90 von oben durch die Öffnung in die Wiege setzen, je Ohr ein Kabelbinder durch die Wandlöcher.
2. Servo auf ZU fahren, Doppel-Arm von oben auf die Welle stecken: kurzer Splint zeigt zu Box A (Lasche bei 90°), langer Splint läuft von 170° bis 290° durch die Lasche von Box B.
3. Rig mit 2 Klettgurten (Schlitze in der Mitte) unter die Drohne, Öffnung zeigt zur Drohne.
4. Servo kurz auf 120°, Boxen von unten einschieben, Servo auf ZU.

## Stromversorgung der Box
1S-LiPo (300 mAh) direkt an VIN/5V des ESP32 geht bis ca. 3,6 V Akkuspannung. Besser: euren Spannungswandler davor (Boost auf 5 V). Laden außerhalb der Box.

## Abwurf
Aus 2–3 m Höhe ohne Fallschirm: Aufprall ca. 6–8 m/s. Endgeschwindigkeit der Mini-Box ca. 15 m/s, also nicht aus großer Höhe.
In der offenen EU-Kategorie ist Abwerfen verboten → nur auf dem Testgelände/mit Genehmigung.
