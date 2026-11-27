# Plan: Billiges Funk-Mesh unter 1 GHz als Starlink-Ersatz für Drohnen (EDTH Berlin)

## Context
Wir sind ein Team aus drei Leuten beim European Defence Tech Hackathon Berlin und haben effektiv zwei Arbeitstage.
Das Problem: Drohnen in der Ukraine verlieren ihre Datenverbindung, wenn Starlink ausfällt oder gestört wird.
Unsere Lösung ist ein Mesh-Netz aus sehr billigen Funkknoten unter 1 GHz. Die Knoten liegen am Boden oder hängen an Ballons.
Über das Netz bekommt die Drohne neue Wegpunkte, und Position und Status kommen zurück.
Das muss auch bei über 160 km/h funktionieren.
- **Ergebnis (Jan):** eine echte Hardware-Demo mit Pitch.
- **Kernnutzen (Jan):** ein Datenrelais. Ortung gehört nur in den Ausblick.
- **Hardware vorhanden:** mehrere ESP32, nRF24L01, nRF52840 und CC1101.
- **Alter Plan:** Ein Teammitglied fügt ihn noch ein. Er wird in diesen Plan eingearbeitet. Die Ballon-Ebene kommt neu dazu (siehe Schritt 0).
- **Repo:** `~/edth-hackathon-berlin` (github.com/janburhoffAI/edth-hackathon-berlin). Bisher steht dort nur das leere Gerüst aus `src/`, `docs/`, `demo/` und `data/`. Es gilt die Regel aus CONTRIBUTING.md: Arbeit auf Branch, Übernahme per PR.

## Technische Eckpunkte (Pitch-fest)
| Frage | Antwort |
|---|---|
| Funk | CC1101 im SRD-Band 868 MHz. 433 MHz bleibt als Ausweichband. Modulation GFSK mit 38,4 kbit/s für Telemetrie, 1,2 kbit/s im Reichweitenmodus. |
| Warum unter 1 GHz | Weniger Dämpfung durch Vegetation und Gelände als bei 2,4 GHz. Die Bauteile kosten wenige Euro. Ein Knoten aus ESP32, CC1101 und Akku kostet unter 15 €. |
| „Gestreute Wellen“ | Troposcatter braucht Sendeleistung im Kilowatt-Bereich und große Antennen, für billige Hardware geht das nicht. Wir lösen das Problem stattdessen mit Höhe: Ein Ballon schafft Sichtverbindung. Das sagen wir im Pitch offen. |
| Ballon-Effekt | Funkhorizont ≈ 4,12·(√h_Ballon + √h_Drohne) km. Ein Ballon in 1 km Höhe kommt auf etwa 130 km, ein Wetterballon in 20 km Höhe auf etwa 580 km. Die tatsächliche Reichweite begrenzt das Linkbudget: Mit dem nackten CC1101 (+10 dBm) sind es realistisch zehn bis wenige zehn Kilometer, mit PA-Modul mehr. |
| 160 km/h | Das sind 44 m/s. Der Doppler-Versatz liegt bei 868 MHz nur bei etwa 130 Hz und ist damit unkritisch. Das eigentliche Problem ist die Übergabe: Am Boden ist die Drohne in rund 45 s aus der Reichweite eines Knotens. Die Lösung ist geflutetes Mesh ohne festen Pfad, bei dem jeder Knoten in Reichweite weiterleitet. Der Ballon deckt die ganze Fläche ab. |
| Latenz | 32 Byte brauchen bei 38,4 kbit/s etwa 10 ms Sendezeit. Mit 3 Hops plus Zufallsverzögerung bleibt die Latenz unter 200 ms. Telemetrie geht mit 1 Hz raus. |
| Störfestigkeit | Einfaches Frequenzspringen über 8 bis 16 Kanäle mit gemeinsamem Schlüssel und Zeitschlitz. Die Störfestigkeit kommt zusätzlich aus der Mesh-Redundanz. |
| Sicherheit | AES-128-CCM mit vorab verteiltem Schlüssel (mbedTLS auf dem ESP32) und Sequenzzähler gegen Replay. |
| Recht (Demo in DE) | Sendebetrieb nur in 869,40–869,65 MHz mit maximal 500 mW ERP und 10 % Duty-Cycle. Der CC1101 liegt bei maximal etwa +12 dBm und bleibt damit sicher darunter. Ballon-Tests nur gefesselt und niedrig, die Regeln der Luftaufsicht beachten. |
| Rolle der Restteile | Der nRF52840 schickt per BLE Daten ans Handy und dient als stromsparender Ballon-Controller (optional). Der nRF24 ist nur Reserve und wird für die Demo nicht gebraucht. |

Nicht Teil des Projekts: Nutzlast, Zielerfassung, Wirkmittel. Das Projekt ist reine Kommunikationsinfrastruktur.

## Architektur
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

## Rollen (3 Personen)
| Wer | Verantwortlich |
|---|---|
| **A – Funk/Firmware** | CC1101-Treiber, Paketformat, Flooding, Verschlüsselung, Frequenzspringen |
| **B – Hardware/Feld** | Knoten löten, Antennen auf 868 MHz bringen (λ/4 ≈ 8,2 cm), Akkus, Ballon-Aufhängung, Reichweitentests, Demo-Video |
| **C – Dashboard/Pitch** (Jan + Claude) | Web-Serial-Dashboard, Reichweiten-Rechner, Deck, Skript, README |

Die Zuordnung zu den GitHub-Namen (janburhoffAI, liamlangedev, vvg101928) legt das Team beim Start fest.

## Zeitplan
**Schritt 0 – heute Abend (≈1 h)**
1. Den alten Plan einfügen und hier einarbeiten. Die Ballon-Ebene ergänzt ihn, der Rest bleibt, wenn er nicht widerspricht.
2. Den Plan als `docs/plan.md` ins Repo legen, dazu Challenge und Lösung in der `README.md` ausfüllen und `docs/architecture.md` anlegen. Alles auf Branch `docs/plan`, PR auf `main`, mergen, pushen.
3. Fehlende Teile bestellen oder besorgen: SMA-Antennen für 868 MHz (oder Draht nach λ/4), Powerbanks, Helium-Ballon mit Schnur, optional ein GPS-Modul (NEO-6M).

**Tag 1 – Funk steht**
- Vormittags: CC1101 an ESP32 per SPI, mit RadioLib Ping-Pong zwischen 2 Knoten, RSSI wird ausgegeben (A und B). Daneben das Dashboard-Gerüst mit Web Serial (C).
- Nachmittags: Paketformat und Flooding über 3 Hops (A). 5 Knoten in Gehäusen mit Akku (B). Karte und Live-Pakete im Dashboard (C).
- Abends: erster Außentest mit Reichweite pro Hop und Latenz, Messwerte in `data/`. Verschlüsselung dazu (A). Reichweiten-Rechner (C).

**Tag 2 – Demo und Pitch**
- Vormittags: Ballon-Relais am Ballon oder hohen Mast. Drohnen-Knoten in Bewegung (Fahrrad oder Auto, Geschwindigkeit ehrlich angeben). Frequenzspringen falls Zeit ist, sonst Ausblick.
- **12:00 Freeze**: `main` taggen (`demo-stable`), danach nur noch Fehlerbehebungen.
- Nachmittags: Backup-Video der Demo, Deck mit 5 bis 7 Folien und Skript, Generalprobe.

## Demo-Ablauf (≈90 s)
1. Normalbetrieb: Die Drohne sendet Telemetrie, das Dashboard zeigt die Position.
2. „Starlink AUS“: Die Verbindung läuft sichtbar übers Mesh, die Hops werden angezeigt.
3. Ein Bodenrelais wird ausgeschaltet: Der Pfad heilt sich selbst über den Ballon.
4. Ein neuer Wegpunkt per Klick kommt mit ACK bei der Drohne an, die Latenz wird angezeigt.
5. Folie: Kosten pro Knoten und Ballons pro 100 km Front, die Zahlen kommen aus dem Rechner.

## Verifikation
- Ping-Pong: mindestens 95 % Zustellung auf 2 m und auf 100 m im Freien.
- 3-Hop-Test: Die Telemetrie kommt an, obwohl Knoten 1 und Knoten 4 einander direkt nicht hören. Das wird mit stark gedrosselter Sendeleistung nachgewiesen.
- Selbstheilung: Nach dem Ausschalten eines Relais läuft die Verbindung innerhalb von 2 s weiter.
- Latenz-Messung per Round-Trip zwischen WAYPOINT und ACK, Wert im Dashboard.
- Bewegungstest mit dem Drohnen-Knoten; Paketverlust protokollieren und als CSV in `data/` ablegen.
- Den Reichweiten-Rechner gegen die gemessenen Werte von Tag 1 prüfen.
