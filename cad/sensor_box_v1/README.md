# Sensor-Box v1 – leichter Prototyp

Flache Box statt Dart: 103 × 67 × 13 mm, ca. 60 g mit Elektronik (der Dart wiegt ca. 400 g).
Kein Servo, keine Finnen, kein Ballast, keine Stange. Unterteil und Deckel rasten ein, ohne Schrauben.

## Druck
`gcode/Sensor_Box_MK4S_06.bgcode`: beide Teile auf einer Platte, MK4S mit 0,6er Düse, 0,2 mm, ca. 1 h, 33 g PLA.
Der Deckel liegt kopfüber auf dem Bett. Einzelteile: `stl/box_01_unterteil.stl`, `stl/box_02_deckel.stl`.

## Inhalt
| Teil | Lage |
|---|---|
| ESP32-DevKit ohne Stiftleisten (Kabel direkt anlöten) | links, USB-C zeigt aus der Stirnseite |
| CC1101 433 MHz | links hinten |
| LiPo 1S, ca. 500 mAh, 5 × 30 × 35 mm | Mitte |
| KY-038 Big Sound | rechts vorne, Mikrofon unter 9 Schalllöchern im Deckel |
| KY-009 RGB-LED | rechts hinten, unter dem LED-Fenster (Ø 5 mm) |
Platinen liegen auf 2-mm-Leisten (Platz für Lötstellen) und stecken in Rahmen. Der Kondensator entfällt, weil es keinen Servo mehr gibt.

## Öffnungen
- 2 Eck-Ösen Ø 4 mm durch Boden und Deckel: eine für die Ballonleine, eine optional für ein Bremsband (1–2 m Stoff- oder Folienstreifen)
- Antenne: 17,3-cm-Draht durch die hintere Stirnseite, hängt als kleiner Schweif nach
- USB-C zum Laden und Flashen

## Strom
LiPo nicht direkt an 5V/VIN: Der Spannungsregler des DevKit braucht mehr als 4,2 V. Lösung: einen kleinen 3,3-V-LDO (z. B. HT7333 oder MCP1700) an den 3V3-Pin oder ein Lademodul mit 3,3-V-Ausgang. Optional einen Schiebeschalter in die Plus-Leitung (Kabel durch die Antennenöffnung).

## Freigabe vom Ballon
Kein Servo mehr. Entweder löst der Träger (Ballon oder Drohne) die Leine, oder ihr baut später einen Brenndraht ein: Nichromdraht um die Nylonleine, geschaltet über einen MOSFET am ESP32.

## Abschätzung Fall
Die Box taumelt im Fall wie eine Spielkarte. Geschätzte Endgeschwindigkeit ca. 11–13 m/s (Dart ohne Fallschirm: bis ca. 70 m/s). Mit Bremsband etwas langsamer und stabiler.
