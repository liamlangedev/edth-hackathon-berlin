# Plan: Billiges Funk-Mesh unter 1 GHz als Starlink-Ersatz für Drohnen (EDTH Berlin)

## Context
Wir sind ein Team aus drei Leuten beim European Defence Tech Hackathon Berlin und haben effektiv zwei Arbeitstage.
Das Problem: Drohnen in der Ukraine verlieren ihre Datenverbindung, wenn Starlink ausfällt oder gestört wird.
Unsere Lösung ist ein Mesh-Netz aus sehr billigen Funkknoten unter 1 GHz. Die Knoten liegen am Boden oder hängen an Ballons.
Über das Netz bekommt die Drohne neue Wegpunkte, und Position und Status kommen zurück.
Das muss auch bei über 160 km/h funktionieren.
- **Ergebnis (Jan):** eine echte Hardware-Demo mit Pitch.
- **Kernnutzen (Jan):** ein Datenrelais. Ortung gehört nur in den Ausblick.
- **Hardware vorhanden:** mehrere ESP32 (inkl. XIAO ESP32-S3, ESP32-C6), XIAO nRF52840 Sense, XIAO MG24 Sense, nRF24L01 und CC1101 (Sub-GHz).
- **Stealth-Mesh-Plan (Valentin) + Ballon-Ebene (Jan):** Beide Pläne sind hier zusammengeführt. Die Boden- und Ballon-Relais nutzen die LPI/LPD-Tarnmechanismen (Zero-Beacon im Stealth-Modus, Hop-by-Hop Re-Encryption, rotierendes CC1101-Sync-Word, FHSS, Dual-Band-Fallback und Whisper-BLE/IMU auf den Sense-Boards).
- **Repo:** `~/edth-hackathon-berlin` (github.com/janburhoffAI/edth-hackathon-berlin). Bisher steht dort nur das leere Gerüst aus `src/`, `docs/`, `demo/` und `data/`. Es gilt die Regel aus CONTRIBUTING.md: Arbeit auf Branch, Übernahme per PR.

## Technische Eckpunkte (Pitch-fest)
| Frage | Antwort |
|---|---|
| Funk (Dual-Band) & Frequenzbereich (Hz) | **CC1101 Sub-GHz:** Chip durchstimmbar in `300–348 MHz`, `387–464 MHz` (**433-MHz-ISM**, 77 MHz Spanne in 396-Hz-Schritten) und `779–928 MHz` (**868-MHz-SRD**, 149 MHz Spanne). Mit den blauen **`CC1101 V2.0 (E07-M1101D, Aufdruck 433M)`** SMA-Modulen funken wir im **433-MHz-Band (`433,05–434,79 MHz`, 6 dB geringere Freiraumdämpfung als 868 MHz, $\lambda/4 \approx 16{,}4\text{ cm}$)** bzw. mit 868-MHz-Modulen auf `868 MHz` ($\lambda/4 \approx 8{,}2\text{ cm}$).<br>**2,4 GHz Fallback (MCUs):** `2.400–2.483,5 MHz` (ESP32-S3/C6) bzw. `2.400–2.500 MHz` (nRF52840 / MG24). |
| Datenrate & Low-Res Bild / Video | Über **3 Hops (Half-Duplex-Mesh)** bleiben netto ca. $\frac{1}{3}$ der 1-Hop-Rate:<br>• **1,2 kbit/s (Anti-Jam 58 kHz):** ~30 B/s netto (1 Telemetrie-Paket/s, maximale Reichweite).<br>• **38,4 kbit/s (Standard GFSK):** ~1,0 kB/s netto (~25 Pakete/s).<br>• **250–500 kbit/s (CC1101 High-Speed MSK/4-FSK):** ~10–12 kB/s netto.<br>**Low-Res Recon-Snapshot / Keyframes (mit `XIAO ESP32-S3 Sense` Kamera):** Ein `128×96` / `160×120` Graustufen-JPEG (~1,5 KB) wird in ~40 Chunks à 38 B zerlegt (Übertragung in ~0,15 s bei 500 kbit/s bzw. ~1,5 s bei 38,4 kbit/s). `WAYPOINT` und `TELEMETRY` haben in der Sendewarteschlange strikte Priorität 1, sodass die Steuerlatenz immer `< 200 ms` bleibt. |
| Warum unter 1 GHz | Weniger Dämpfung durch Vegetation, Gebäude und Gelände als bei 2,4 GHz (bei 433 MHz nochmals 6 dB weniger Pfadverlust als bei 868 MHz). Die Bauteile kosten wenige Euro. Ein Knoten aus MCU, CC1101 und Akku kostet unter 15 €. |
| „Gestreute Wellen“ | Troposcatter braucht Sendeleistung im Kilowatt-Bereich und große Antennen, für billige Hardware geht das nicht. Wir lösen das Problem stattdessen mit Höhe: Ein Ballon schafft Sichtverbindung. Das sagen wir im Pitch offen. |
| Ballon-Effekt | Funkhorizont ≈ 4,12·(√h_Ballon + √h_Drohne) km. Ein Ballon in 1 km Höhe kommt auf etwa 130 km, ein Wetterballon in 20 km Höhe auf etwa 580 km. Die tatsächliche Reichweite begrenzt das Linkbudget: Mit dem nackten CC1101 (+10 dBm) sind es realistisch zehn bis wenige zehn Kilometer, mit PA-Modul mehr. |
| 160 km/h | Das sind 44 m/s. Der Doppler-Versatz liegt bei 868 MHz nur bei etwa 130 Hz und ist damit unkritisch. Das eigentliche Problem ist die Übergabe: Am Boden ist die Drohne in rund 45 s aus der Reichweite eines Knotens. Die Lösung ist geflutetes Mesh ohne festen Pfad, bei dem jeder Knoten in Reichweite weiterleitet. Der Ballon deckt die ganze Fläche ab. |
| Latenz | Ein Paket hat höchstens 48 B (siehe Paketformat), mit Präambel, Sync-Word, Länge und CRC rund 57 B auf der Luft. Das braucht bei 38,4 kbit/s etwa 12 ms Sendezeit (im 250-kBaud-Burst-Modus etwa 2 ms). Mit 3 Hops plus Zufallsverzögerung bleibt die Latenz unter 200 ms. Telemetrie geht mit 1 Hz (oder ereignisgesteuert über IMU) raus. |
| Stealth & LPI/LPD (Tarnung gegen Peilung) | 1. **Zero-Beacon im Stealth-Betrieb:** Keine periodischen `HELLO`-Baken nötig, da Managed Flooding mit RSSI-Backoff ohne Routing-Tabellen auskommt (`HELLO` ist nur für Diagnose/Demo schaltbar).<br>2. **Rotierendes Hardware-Sync-Word (`SYNC1`/`SYNC0`):** Pro Zeitschlitz wird aus `HMAC(TeamKey, TimeSlot)` neben dem Kanal auch das 16-Bit CC1101-Sync-Word neu abgeleitet – fremde Scanner/Flipper triggern nicht auf unsere Pakete.<br>3. **Zero-Header & Hop-by-Hop Re-Encryption:** Auch die Header (`ver\|typ\|src\|dst\|seq\|ttl`) liegen im verschlüsselten Teil. Jedes Relais dekrementiert `ttl` und verschlüsselt das Paket mit einem **neuen zufälligen IV** neu, sodass Pakete über mehrere Hops hinweg nicht korrelierbar sind. |
| Störfestigkeit (FHSS) | Kryptografisches Frequenzspringen (`HMAC-SHA256(TeamKey, TimeSlot)`) über die CC1101-Kanäle (`CHANNR`). Durch Vorab-Kalibrierung der PLL (`FSCAL`-Cache im RAM) dauert ein Kanalwechsel `< 150 µs`. Die Uhrzeit wird huckepack (Piggyback-Timestamp) in jedem gültigen Datenpaket nachsynchronisiert. |
| Jamming-Resilienz („Ist das jammable?“) | **Schmalband-, Follower- & Spoofing-Jammer:** laufen durch FHSS, kurze Bursts, rotierendes Hardware-Sync-Word (`SYNC1`/`SYNC0`, Filterung direkt im CC1101-Demodulator bei 0 % MCU-Last) und `MIC`-Prüfung ins Leere.<br>**Breitband-Barrage-Jammer (Rauschen über das ganze 868-MHz-Band):** Physikalisch vor Ort möglich, wird aber durch eine **3-stufige Eskalation** abgefangen:<br>1. **58-kHz-Schmalbandfilter am CC1101 (1,2 kBaud):** zieht `MDMCFG4.CHANBW` von 540 kHz auf 58 kHz zu (~90–99 % der Breitband-Rauschleistung werden ausgeblendet, ~18 dB Gewinn).<br>2. **Cross-Band Escape (2,4 GHz DSSS / 433 MHz):** weicht auf ein zweites Frequenzband aus, das eine 868-MHz-Störendstufe nicht abdeckt.<br>3. **Räumliches Umrouten über den Ballon:** da ein Boden-Jammer mit $1/r^4$ gedämpft wird, routet das Flooding außen herum bzw. steil nach oben über das Ballon-Relais. |
| GPS-Denied Lokalisierung („Was, wenn GPS gejammt ist?“) | Wo Starlink gejammt wird, fällt meist auch GPS (GNSS) aus. Unser Mesh wird dann selbst zum **lokalen Backup-Positionierungssystem (PNT)**:<br>1. **Multi-Relay RSSI-Trilateration („Inverses GPS“):** Bodenrelais und Ballon sitzen an bekannten Ankerkoordinaten $(x_i, y_i, z_i)$ und hängen ihren gemessenen Empfangs-RSSI an weitergeleitete Drohnen-Pakete an (zum Ballon herrscht freie Sicht / LOS ohne Bodendämpfung). Das Dashboard berechnet aus 3–4 Relais-Ringen per Trilateration / Weighted Centroid die Position (im Dashboard über Schalter `[GPS JAMMED]` demonstrierbar).<br>2. **IMU Dead Reckoning + Relay-Checkpoint-Reset:** Die `LSM6DS3`-IMU stützt den Bewegungsvektor zwischen den Knoten; beim Überflug eines Bodenrelais (RSSI-Peak $> -45\text{ dBm}$) wird der IMU-Drift hart auf die bekannte Relais-Koordinate zurückgesetzt.<br>3. **Hardware-Doppler & Time-of-Flight (Ausblick):** CC1101 `FREQEST`-Register erkennt den Doppler-Nulldurchgang ($\pm 128\text{ Hz}$ bei 160 km/h) beim Passieren eines Relais; ESP32-S3/C6 bietet auf 2,4 GHz Hardware-FTM (`802.11mc` Laufzeitmessung auf 1–3 m) und Optical Flow über die S3-Sense-Kamera. |
| Sicherheit | **AES-128-CCM** mit vorab verteiltem Schlüssel (mbedTLS auf dem ESP32, Hardware-AES auf nRF52840/MG24) inklusive Header-Verschlüsselung, Sequenzzähler gegen Replay und Hardware Data-Whitening am CC1101. Die CCM-Nonce (13 B) entsteht aus `random_iv` (6 B) plus festem Auffüllwert. Bei 6 B Zufall drohen Nonce-Kollisionen erst nach Millionen Paketen, für den Hackathon reicht das. ChaCha20-Poly1305 nur als Alternative, falls CCM auf einem Board Probleme macht. |
| Recht (Demo in DE) | Sendebetrieb nur in 869,40–869,65 MHz mit maximal 500 mW ERP und 10 % Duty-Cycle. Der CC1101 liegt bei maximal etwa +12 dBm und bleibt damit sicher darunter. Ballon-Tests nur gefesselt und niedrig, die Regeln der Luftaufsicht beachten. **Achtung, Konflikt mit FHSS:** Das Teilband ist nur 250 kHz breit. Darin passen bei 38,4 kbit/s GFSK nur etwa 2 Kanäle, und der 250-kBaud-Burst passt gar nicht hinein. Für die Demo deshalb FHSS nur über diese 2 Kanäle oder mit gedrosselter Leistung in anderen SRD-Teilbändern (dort gelten 25 mW und 0,1–1 % Duty-Cycle). Die genauen Grenzen vor dem Außentest in der Allgemeinzuteilung der BNetzA prüfen. |
| Rolle der Hardware & Sense-Boards | **ESP32 (S3/C6) + CC1101** bilden die Standard-Relais. **XIAO nRF52840 Sense & MG24 Sense** bringen eine **Onboard-6-Achsen-IMU (`LSM6DS3`)** mit (automatische Bewegungserkennung am Knoten / Wind-&-Lagestabilität am Ballon) und erlauben per **`-20 dBm` Whisper-BLE (wenige Meter Reichweite, je nach Umgebung, 0 Advertising im Connected-State, IMU-Double-Tap zum Reconnect)** eine unsichtbare Smartphone-Anbindung (WebBluetooth, inkl. Handy-GPS) neben USB Web Serial. |

Nicht Teil des Projekts: Nutzlast, Zielerfassung, Wirkmittel. Das Projekt ist reine Kommunikationsinfrastruktur.

## Architektur
```
[Laptop / Handy Dashboard] --USB Web Serial / -20 dBm Whisper-BLE-- [Bodenstation MCU+CC1101]
                                         ~~ 868 MHz Stealth Mesh (FHSS + Sync-Rotation) ~~
             [Bodenrelais 1] ~~ [Bodenrelais 2] ~~ [Ballon-Relais (hoch, LOS + IMU)]
                                         ~~
                                  [Drohnen-/Mobil-Knoten MCU+CC1101+IMU/GPS]
```
- **Firmware** (`src/firmware/`): PlatformIO mit Arduino-ESP32 / XIAO und **RadioLib** (unterstützt CC1101 und nRF24 sowie CC1101-Registerzugriff für Fast-FHSS & rotierendes Sync-Word). Eine Firmware für alle Knoten, die Rolle kommt per Build-Flag oder Konfiguration.
  - Paketformat (Zero-Header Stealth, höchstens 48 B): `random_iv (6 B) | ciphertext (ver | typ | src | dst | seq | ttl | sync_ts = 11 B, payload ≤ 23 B) | MIC (8 B)`. Telemetrie (Lat/Lon, Höhe, Tempo, IMU-Status, Akku, RSSI) passt in etwa 14 B. Bei jedem Hop wird `ttl` dekrementiert und das Paket mit neuem `random_iv` neu verschlüsselt (Hop-by-Hop Re-Encryption).
  - Typen: `WAYPOINT`, `TELEMETRY` (Position, Höhe, Geschwindigkeit/IMU-Status, Akku), `TEXT_REQ` (Anfragen/Kurznachrichten), `ACK`, `HELLO` (RSSI/LQI an Nachbarn – im Stealth-Modus deaktiviert / Zero-Beacon).
  - Weiterleitung als Managed Flooding: Cache der zuletzt gesehenen `(src, seq)`, TTL 4, Zufallsverzögerung von 0 bis 25 ms (RSSI-gewichtet: Knoten mit schwächerem RSSI leiten zuerst weiter, um maximale Distanz pro Hop zu überbrücken).
- **Dashboard** (`src/dashboard/`): eine einzelne HTML-Seite für Chrome, die über die **Web Serial API** (USB) oder **WebBluetooth API** (`-20 dBm` Whisper-BLE) direkt mit der Bodenstation spricht. Es gibt kein Backend, die Seite läuft offline.
  - Karte mit Knoten, IMU-/Bewegungsstatus, aktivem Pfad, RSSI, Latenz und Paketverlust.
  - Schalter „Starlink AUS“ (in der Demo simuliert) und „Stealth Mode (Zero-Beacon + FHSS)“.
  - Wegpunkt, Status-Anfrage oder Nachricht per Klick senden.
- **Reichweiten-Rechner** (`src/sim/coverage.py`, läuft unter Python 3.9): Funkhorizont und Linkbudget für Ballonhöhen. Daraus entsteht die Grafik für den Pitch, wie viele Ballons pro 100 km Frontlinie nötig sind.

## Prioritäten (was in zwei Tagen realistisch ist)
Der Stealth-Teil ist umfangreich. Damit die Demo sicher steht, gilt folgende Reihenfolge:

| Stufe | Inhalt |
|---|---|
| **Muss** (Demo hängt davon ab) | CC1101-Ping-Pong, Paketformat, Managed Flooding über 3 Hops, AES-128-CCM, Dashboard mit Web Serial, Ballon-Relais, Selbstheilung |
| **Soll** (wenig Aufwand, starkes Pitch-Argument) | Zero-Header, Hop-by-Hop Re-Encryption, Zero-Beacon (`HELLO` abschaltbar), rotierendes Sync-Word, CC1101-Schmalband-Fallback (1,2 kBaud / 58 kHz Filter bei hohem RSSI-Rauschflur) |
| **Kann** (falls Zeit, sonst Ausblick im Pitch) | Fast-FHSS mit `FSCAL`-Cache, Whisper-BLE mit IMU-Double-Tap, 2,4-GHz-Fallback, Reichweiten-Rechner-Feinschliff |

Im Pitch nur als „läuft“ zeigen, was in der Demo wirklich läuft. Alles andere heißt „Ausblick“.

### Pitch-Antwort für das Jury-Q&A: „Kann man euer System jammen?“
> *„Mit einem normalen Einkanal-, Follower- oder Spoofing-Jammer: **Nein**, wegen kurzer Bursts, FHSS, rotierendem Hardware-Sync-Word im CC1101-Demodulator und AES-CCM-Prüfung. Will der Gegner uns stören, zwingen wir ihn zu einem **Hochenergie-Breitband-Barrage-Jammer**. Und selbst darauf reagiert unser System dreistufig: 1. Der CC1101 zieht das Empfangsfilter auf **58 kHz Schmalband (1,2 kBaud)** zu und blendet > 90 % der Breitband-Rauschleistung aus (+18 dB Gewinn), 2. der Knoten weicht lokal auf sein **2,4-GHz-DSSS-Radio** aus, und 3. das Mesh routet **räumlich über den Ballon** um die gestörte Bodenzone herum. Ein 15-€-Knoten zwingt den Gegner also, einen teuren Breitband-Störsender einzuschalten, der selbst wie ein Leuchtturm für die eigene Aufklärung strahlt.“*

## Offene Punkte
- **Zeit-Synchronisation beim Start:** Sync-Word und Kanal hängen vom Zeitschlitz ab, Baken gibt es im Stealth-Modus nicht. Ein frisch gestarteter Knoten hört das Netz also erst, wenn seine Uhr stimmt. Vorschlag für die Demo: Die Uhrzeit beim Booten per USB vom Laptop (oder per GPS) setzen. Zeitschlitz etwa 1 s mit Schutzabstand, weil der Quarz um etwa 20 ppm driftet.
- **Rollen** A/B/C den drei Leuten zuordnen und in der README-Teamtabelle eintragen.
- **Frequenzplan** für FHSS im Rahmen der Frequenzregeln festlegen (siehe Zeile „Recht“).

## Rollen (3 Personen)
| Wer | Verantwortlich |
|---|---|
| **A – Funk/Firmware** | CC1101-Treiber, Paketformat, Flooding, Verschlüsselung, Frequenzspringen |
| **B – Hardware/Feld** | Knoten löten, Antennen auf 868 MHz bringen (λ/4 ≈ 8,2 cm), Akkus, Ballon-Aufhängung, Reichweitentests, Demo-Video |
| **C – Dashboard/Pitch** (Jan + Claude) | Web-Serial-Dashboard, Reichweiten-Rechner, Deck, Skript, README |

Die Zuordnung zu den GitHub-Namen (janburhoffAI, liamlangedev, vvg101928) legt das Team beim Start fest.

## Zeitplan
**Schritt 0 – heute Abend (≈1 h)**
1. ~~Den alten Plan einfügen und hier einarbeiten.~~ Erledigt (Valentins Stealth-Mesh-Plan und die Ballon-Ebene sind zusammengeführt, Widersprüche bereinigt).
2. ~~Den Plan als `docs/plan.md` ins Repo legen, README ausfüllen, `docs/architecture.md` anlegen, PR auf `main`.~~ Erledigt mit PR #1.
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
