# Architektur

Quelle und Begründungen: [plan.md](plan.md).

```
[Laptop / Handy Dashboard]
   │  (USB Web Serial ODER -20 dBm Whisper-BLE ~1 m)
   ▼
[Bodenstation: ESP32 / XIAO + CC1101]
   ~~ 868 MHz Stealth Mesh (FHSS + Rotierendes Sync-Word + Hop Re-Encryption) ~~
   ~~ (Optionaler 2,4 GHz DSSS / Coded PHY Fallback bei Sub-GHz Jamming)      ~~
   ├──► [Bodenrelais 1] ──► [Bodenrelais 2] ──┐
   └──► [Ballon-Relais (hoch, LOS + IMU)] ────┼──► [Drohnen-/Mobil-Knoten (MCU + CC1101 + IMU/GPS)]
```

## 1. Firmware (`src/firmware/`)
- **Stack:** PlatformIO mit Arduino-ESP32 / XIAO und **RadioLib** (unterstützt CC1101, nRF24 sowie direkte CC1101-SPI-Registersteuerung für Fast-FHSS). Eine Firmware für alle Knoten, die Rolle kommt per Build-Flag oder Konfiguration.
- **Logisches Paketformat (≤ 48 B über die Luft):**
  - Übertragung (Outer Frame): `random_iv (6 B) | ciphertext (ver | typ | src | dst | seq | ttl | sync_ts = 11 B, payload ≤ 23 B) | mic_tag (8 B)`, zusammen höchstens 48 B.
  - Verschlüsselung: AES-128-CCM, Nonce = `random_iv` + fester Auffüllwert auf 13 B.
  - Keine unverschlüsselten Header im Klartext (**Zero-Header Stealth**): Ein Knoten erkennt ein gültiges Team-Paket ausschließlich am gültigen Auth-Tag (`MIC`).
  - **Hop-by-Hop Re-Encryption:** Beim Weiterleiten dekrementiert das Relais `ttl`, würfelt einen **komplett neuen `random_iv`** und verschlüsselt das Paket neu. Dadurch sind eingehendes und ausgehendes Paket am Relais Bit für Bit unkorrelierbar.
- **Nachrichtentypen (`typ`):**
  - `WAYPOINT`: Zielkoordinaten / Kommando / Taktische Anfrage an Knoten oder Drohne.
  - `TELEMETRY`: Position (komprimiertes GPS Lat/Lon), Höhe, Geschwindigkeit/Bewegungsstatus (aus Onboard-IMU `LSM6DS3`), Akku, letzter Hop-RSSI.
  - `TEXT_REQ`: Kurznachricht oder Status-Anfrage zwischen Teilnehmern.
  - `ACK`: Ende-zu-Ende-Empfangsbestätigung (inkl. Round-Trip-Latenzmessung).
  - `HELLO`: optionaler Diagnose-Beacon (RSSI/LQI an Nachbarn); im **Stealth-Modus deaktiviert (Zero-Beacon / 100 % Funkstille im Leerlauf)**.
- **Weiterleitung (Managed Flooding mit RSSI-Backoff):**
  - Ring-Cache der zuletzt gesehenen `(src, seq)` Paare gegen Duplikate, `TTL = 4`.
  - Zufallsverzögerung (Jitter) von `0` bis `25 ms`, gewichtet mit dem Empfangs-RSSI: Knoten mit **schwächerem RSSI** (also weiter entfernt vom Sender) warten kürzer und leiten zuerst weiter, um maximale Distanz pro Hop zu gewinnen.

## 2. Stealth & Anti-Jamming Engine (CC1101 + Dual-Band)
- **Kryptografisches Fast-FHSS & Rotierendes Sync-Word:**
  - Aus `HMAC-SHA256(TeamKey, TimeSlot)` werden synchron für jeden Zeitschlitz abgeleitet:
    1. Der aktuelle Kanal (`CHANNR` im 868-MHz- bzw. 433-MHz-Band).
    2. Das 16-Bit Hardware-Sync-Word des CC1101 (`SYNC1`, `SYNC0`), sodass fremde Scanner/Flipper Zero nicht auf die Präambel triggern.
  - **PLL Pre-Calibration (`FSCAL` Caching):** Beim Booten kalibriert der CC1101 alle genutzten Hop-Kanäle einmal vor und speichert `FSCAL3..1` im RAM ($\rightarrow$ Kanalwechsel in `< 150 µs`).
  - **Piggyback-Zeitsynchronisation:** Jedes entschlüsselte Paket korrigiert über `sync_ts` den Quarz-Drift der Empfänger ohne eigene Sync-Baken.
  - **Start-Synchronisation (offen):** Ohne Baken hört ein frisch gestarteter Knoten das Netz erst mit korrekter Uhr. Für die Demo wird die Zeit beim Booten per USB vom Laptop oder per GPS gesetzt.
  - **Frequenzregeln:** Das Demo-Band 869,40–869,65 MHz ist nur 250 kHz breit (etwa 2 Kanäle bei 38,4 kbit/s). Details in [plan.md](plan.md), Zeile „Recht“.
- **Abwehr nach Jammer-Typ & 3-Stufen-Eskalation gegen Breitband-Jammer:**
  - **Spot-Jammer (feste Frequenz):** wird durch FHSS übersprungen.
  - **Reaktiver Follower-Jammer:** kurze Paketdauer (2–12 ms) und Zero-Beacon verhindern rechtzeitiges Einschwingen auf den aktiven Hop.
  - **Protokoll-/Spoofing-/Replay-Jammer:** fremde Pakete scheitern bereits im CC1101-Demodulator am rotierenden 16-Bit `SYNC1`/`SYNC0`-Wort (kein Interrupt an der MCU) bzw. am `AES-128-CCM` Auth-Tag (`MIC`) und werden niemals ins Mesh geflutet.
  - **Breitband-Barrage-Jammer (Erkennung über CC1101 `RSSI`-Rauschflur / CCA):**
    1. **Stufe 1 – Schmalband-Filter-Zoom (CC1101):** Umschalten auf 1,2 kbit/s GFSK mit `MDMCFG4.CHANBW = 58 kHz` (statt 200–540 kHz). Filtert > 90 % der Breitband-Rauschleistung physikalisch weg und bringt ~18 dB Link-Budget.
    2. **Stufe 2 – Cross-Band Escape:** Parallel- oder Ausweich-Hop über das Onboard-2,4-GHz-Radio der MCU (802.15.4 DSSS / BLE Coded PHY / Wi-Fi LR) bzw. 433 MHz aus der lokalen Störzone heraus.
    3. **Stufe 3 – Spatial Routing über Ballon-Relais:** Fällt ein Bodenrelais im Nahfeld eines Boden-Jammers ($1/r^4$-Dämpfung) aus, heilt das Managed Flooding den Pfad automatisch über benachbarte Knoten oder steil nach oben über das Ballon-Relais.
- **Whisper-BLE & Onboard-IMU (Sense-Boards):**
  - Auf den **XIAO nRF52840 Sense / MG24 Sense** liefert die integrierte IMU (`LSM6DS3`) automatisch den Bewegungszustand (*Ruhend, In Bewegung, Hohe Dynamik / Ballon-Neigung*).
  - Für mobile Teilnehmer im Feld kann neben USB Web Serial eine **`-20 dBm` Whisper-BLE-Verbindung** (Reichweite wenige Meter zum eigenen Handy, kein Advertising im verbundenen Zustand, Aufwecken per IMU-Double-Tap) genutzt werden.

## 3. Einheitliches Hardware-Pinout (MCU ↔ Blaue CC1101 V2.0 / `E07-M1101D` SMA-Module)
Auf den blauen `CC1101 V2.0 (E07-M1101D)` Modulen mit SMA-Buchse ist die 2×4-Stiftleiste mit **`1` (eckiges Pad unten links)** bis **`8` (oben rechts)** nummeriert. Falls die Module den Aufdruck **`433M`** tragen, ist das Anpassnetzwerk auf **433 MHz** abgestimmt (`radio.begin(433.92)`, Antennenlänge $\lambda/4 \approx 16{,}4\text{ cm}$, 6 dB geringere Freiraumdämpfung als 868 MHz).

| Pin am `E07-M1101D` | CC1101 Signal | XIAO (ESP32-S3 / C6 / nRF52840 / MG24) | Standard ESP32 DevKit | Funktion |
| :---: | :--- | :--- | :--- | :--- |
| **1** *(eckiges Pad, u. l.)* | **GND** | `GND` | `GND` | Masse |
| **2** *(oben links)* | **VCC** | `3V3` | `3V3` | 3,3 V Versorgung (niemals 5 V!) |
| **3** *(unten, 2. v. l.)* | **GDO0** | `D2` | `GPIO 4` | Paket-Interrupt (TX/RX Sync-Word Trigger) |
| **4** *(oben, 2. v. l.)* | **CSN (SS)** | `D7` | `GPIO 5` | SPI Chip Select |
| **5** *(unten, 3. v. l.)* | **SCK** | `D8` (`SCK`) | `GPIO 18` | SPI Clock |
| **6** *(oben, 3. v. l.)* | **MOSI** | `D10` (`MOSI`) | `GPIO 23` | SPI MOSI |
| **7** *(unten rechts)* | **MISO** | `D9` (`MISO`) | `GPIO 19` | SPI MISO |
| **8** *(oben rechts)* | **GDO2** | `D3` *(oder frei)* | `GPIO 16` *(oder frei)* | Optionaler Status-Pin |

## 4. GPS-Denied Lokalisierung („Was, wenn GPS gejammt ist?“)
Wo Starlink gestört wird, fällt meist auch GPS (GNSS) aus. Unser Mesh dient dann selbst als **lokales Backup-Positionierungssystem (PNT)**:
1. **Multi-Relay RSSI-Trilateration („Inverses GPS“ über Relais & Ballon):**
   - Die Bodenrelais und der gefesselte Ballon sitzen an **bekannten Ankerkoordinaten $(x_i, y_i, z_i)$**.
   - Jedes Relais hängt beim Weiterleiten eines Drohnen-Pakets seinen gemessenen Empfangs-RSSI (`hop1_rssi`) und seine `relay_id` an.
   - Insbesondere zum **Ballon-Relais herrscht freie Sichtverbindung (Line-of-Sight)** ohne Boden-Mehrwegeeffekte, sodass der RSSI sauber mit der Distanz korreliert. Das Dashboard berechnet aus 3–4 Relais-Ringen per Trilateration / Weighted Centroid die geschätzte Position (im Dashboard schaltbar über **`[GPS JAMMED]`**).
2. **IMU Dead Reckoning + Relay-Checkpoint-Reset:**
   - Zwischen den Relais stützt die Onboard-IMU (`LSM6DS3` auf den Sense-Boards) den Bewegungsvektor.
   - Passiert die Drohne ein Bodenrelais im Nahbereich (scharfes RSSI-Maximum $> -45\text{ dBm}$, Radius $< 30\text{ m}$), wird der aufgelaufene IMU-Drift hart auf die bekannte Koordinate dieses Bodenrelais zurückgesetzt (**Checkpoint-Reset**).
3. **Hardware-Doppler (`FREQEST`) & 2,4-GHz Time-of-Flight (Ausblick):**
   - Das CC1101-Register **`FREQEST (0x32)`** misst bei jedem Paket den Trägerfrequenz-Versatz (Doppler-Shift bis $\pm 128\text{ Hz}$ bei 160 km/h) und erkennt am Nulldurchgang den exakten Passierzeitpunkt (Closest Point of Approach, CPA).
   - Auf 2,4 GHz unterstützen `ESP32-S3` und `ESP32-C6` Hardware-Laufzeitmessung (**IEEE 802.11mc FTM / Round-Trip-Time** auf 1–3 m genau), und die Kamera des `XIAO ESP32-S3 Sense` erlaubt **Optical Flow** (Geschwindigkeit über Grund ohne Funk und ohne GPS).

## 5. Frequenz-Bandbreite, Datenraten & Low-Res Recon-Snapshots
| Modus | Brutto-Rate (Air) | Netto (1 Hop) | Netto über **3 Hops (Mesh)** | Anwendung |
| :--- | :--- | :--- | :--- | :--- |
| **CC1101 Anti-Jam (58 kHz Filter)** | `1,2 kbit/s` | ~100 B/s | **~30 B/s** | Notfall-Telemetrie & Wegpunkte bei starkem Jamming / max. Distanz |
| **CC1101 Standard-Telemetrie** | `38,4 kbit/s` | ~3,2 kB/s | **~1,0 kB/s** | Standard-Mesh (25 Pakete/s) + On-Demand Recon-Snapshot (~1,5 s pro Bild) |
| **CC1101 High-Speed Burst** | `250–500 kbit/s` | ~20–35 kB/s | **~7–12 kB/s** | Schnelle `< 2 ms` Stealth-Bursts + Keyframe-Bildstream (4–7 FPS) |
| **2,4 GHz MCU (Raw Wi-Fi / BLE / 15.4)** | `2–54 Mbit/s` | ~140–1.500 kB/s | **~45–400 kB/s** | Lokaler High-Speed-Fallback & flüssiges QVGA-Video (15–25 FPS) |

- **Prioritäts-Queue für Bild-Chunks (`XIAO ESP32-S3 Sense`):** Ein `128×96` oder `160×120` Graustufen-JPEG (~1,5 KB) wird in ~40 Pakete (`TYP_IMG_CHUNK`) aufgeteilt. `WAYPOINT`, `ACK` und `TELEMETRY` überholen Bild-Pakete an jedem Relais sofort, damit die Steuerlatenz unter `< 200 ms` bleibt.

## 6. Dashboard (`src/dashboard/`)
- Eine einzelne HTML-Seite für Chrome, die über die **Web Serial API** (Laptop per USB) oder **WebBluetooth API** (Smartphone per `-20 dBm` Whisper-BLE) direkt mit dem lokalen Knoten spricht. Kein Backend, 100 % offline-fähig.
- Karte mit allen Knoten, Bewegungs-/IMU-Status, aktivem Multi-Hop-Pfad (inkl. Ballon-Relais), RSSI, Round-Trip-Latenz und Paketverlust.
- Schalter **„Starlink AUS“**, **„GPS JAMMED (Mesh-Trilateration aktiv)“** sowie **„Stealth Mode (Zero-Beacon + FHSS)“**.
- Wegpunkt, Status-Anfrage, Recon-Snapshot oder Kurznachricht per Klick senden (mit Live-ACK `✓✓`).

## 7. Reichweiten-Rechner (`src/sim/coverage.py`, Python 3.9+)
- Berechnet Funkhorizont und Linkbudget (FSPL + Fading-Reserve für 868 MHz / 433 MHz CC1101) für Boden- und Ballonhöhen.
- Erzeugt die Pitch-Grafik: Abdeckung pro Knoten und benötigte Ballon-Relais pro 100 km Frontlinie.

