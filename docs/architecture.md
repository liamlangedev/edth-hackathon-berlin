# Architektur

Quelle und Begründungen: [plan.md](plan.md).

```
[Laptop-Dashboard] --USB/Web Serial-- [Bodenstation ESP32+CC1101]
                                         ~~ 868 MHz Mesh ~~
             [Bodenrelais 1] ~~ [Bodenrelais 2] ~~ [Ballon-Relais (hoch)]
                                         ~~
                                  [Drohnen-Knoten ESP32+CC1101+GPS-Sim]
```
- **Firmware** (`src/firmware/`): PlatformIO mit Arduino-ESP32 und **RadioLib** (unterstützt CC1101 und nRF24). Eine Firmware für alle Knoten, die Rolle kommt per Build-Flag oder Konfiguration.
  - Paketformat: `ver | typ | src | dst | seq | ttl | payload ≤ 40 B | MIC`.
  - Typen: `WAYPOINT`, `TELEMETRY` (Position, Höhe, Geschwindigkeit, Akku), `ACK`, `HELLO` (RSSI/LQI an Nachbarn).
  - Weiterleitung als Managed Flooding: Cache der zuletzt gesehenen (src, seq), TTL 4, Zufallsverzögerung von 0 bis 20 ms. Knoten mit schwachem RSSI warten länger, damit weiter entfernte Knoten zuerst weiterleiten.
- **Dashboard** (`src/dashboard/`): eine einzelne HTML-Seite für Chrome, die über die Web Serial API direkt mit der Bodenstation spricht. Es gibt kein Backend, die Seite läuft offline.
  - Karte mit Knoten, aktivem Pfad, RSSI, Latenz und Paketverlust.
  - Schalter „Starlink AUS“ (in der Demo simuliert).
  - Wegpunkt per Klick senden.
- **Reichweiten-Rechner** (`src/sim/coverage.py`, läuft unter Python 3.9): Funkhorizont und Linkbudget für Ballonhöhen. Daraus entsteht die Grafik für den Pitch, wie viele Ballons pro 100 km Frontlinie nötig sind.

