# Schaltpläne und Pinbelegung

Die Pinbelegung MCU ↔ CC1101 ist dieselbe wie in [docs/architecture.md](../docs/architecture.md), Abschnitt 3. Dazu kommen GDO2, Strom, GPS und der optionale nRF24.
Auf allen XIAO-Boards (ESP32-S3, ESP32-C6, nRF52840 Sense, MG24 Sense) sind die Pins mit `D0`–`D10` beschriftet, deshalb gilt die gleiche Verdrahtung für alle.

> **Regel Nr. 1:** CC1101 und NEO-6M hängen an **3V3**, niemals an `5V`. Vor dem ersten Einschalten mit dem Multimeter nachmessen.

---

## 1. Basis-Knoten (Bodenrelais, Ballon, Ersatz)

XIAO ESP32-S3 / C6 + CC1101 + LiPo + Schalter.

```
                         LiPo 1S 3,7 V (JST-PH)
                         (+) ──o/ o── SS12D00 ──────► BAT+  (Pad unten am XIAO)
                         (−) ───────────────────────► BAT−  (Pad unten am XIAO)

   XIAO ESP32-S3 / C6                                 CC1101-Modul (868 MHz)
  ┌────────────────────┐                             ┌──────────────────────┐
  │ 3V3  ●─────────────┼──────┬──────┬───────────────┤ VCC                  │
  │                    │    10µF   100nF             │                      │
  │ GND  ●─────────────┼──────┴──────┴───────────────┤ GND                  │
  │ D8  (SCK)  ●───────┼─────────────────────────────┤ SCK                  │
  │ D9  (MISO) ●───────┼─────────────────────────────┤ MISO (SO / GDO1)     │
  │ D10 (MOSI) ●───────┼─────────────────────────────┤ MOSI (SI)            │
  │ D7         ●───────┼─────────────────────────────┤ CSN                  │
  │ D2         ●───────┼─────────────────────────────┤ GDO0  (Paket-IRQ)    │
  │ D3         ●───────┼─────────────────────────────┤ GDO2  (optional)     │
  │                    │                             │ ANT ●───── λ/4 8,2 cm│
  │ USB-C  ◄── Laptop / Laden                        │      (oder SMA)      │
  └────────────────────┘                             └──────────────────────┘
```

| Netz | XIAO | CC1101 | Hinweis |
|---|---|---|---|
| 3V3 | `3V3` | VCC | 10 µF + 100 nF direkt am Modul gegen GND |
| GND | `GND` | GND | |
| SCK | `D8` | SCK | |
| MISO | `D9` | MISO / SO / GDO1 | Pin heißt je nach Modul unterschiedlich |
| MOSI | `D10` | MOSI / SI | |
| CS | `D7` | CSN | |
| IRQ | `D2` | GDO0 | Pflicht für RadioLib (Paket empfangen / gesendet) |
| GPIO | `D3` | GDO2 | optional, nur wenn Firmware es nutzt |
| Akku + | BAT+-Pad | – | über Schiebeschalter |
| Akku − | BAT−-Pad | – | |

RadioLib-Initialisierung dazu:

```cpp
#include <RadioLib.h>
// Module(cs, irq = GDO0, rst = nicht vorhanden, gpio = GDO2)
CC1101 radio = new Module(D7, D2, RADIOLIB_NC, D3);

void setup() {
  Serial.begin(115200);
  int state = radio.begin(868.0);          // bei 433-MHz-Modulen: 433.92
  Serial.printf("CC1101 begin: %d\n", state); // 0 = ok, -2 = Chip nicht gefunden
}
```

**Akku-Hinweise**
- Die XIAO ESP32-S3/C6 laden den Akku über USB-C, sobald USB steckt. Der Schalter trennt nur die Entladung.
- Am Akku-Betrieb liegt am `5V`-Pin **keine** Spannung an. Alles, was Strom braucht, hängt an `3V3`.
- Powerbank statt LiPo geht, aber viele Powerbanks schalten bei < 50–100 mA Last ab. Ein Relais zieht ca. 60–100 mA, das liegt genau an der Grenze. Powerbank mit „Low-Current“- oder „Always-on“-Modus nehmen oder testen.

---

## 2. Bodenstation (ESP32 DevKit am Laptop)

Strom und Daten kommen über USB vom Laptop (Web Serial im Dashboard). Kein Akku.

```
   ESP32 DevKit (WROOM-32)                        CC1101-Modul (868 MHz)
  ┌────────────────────┐                         ┌──────────────────────┐
  │ 3V3      ●─────────┼────┬──────┬─────────────┤ VCC                  │
  │                    │  10µF   100nF           │                      │
  │ GND      ●─────────┼────┴──────┴─────────────┤ GND                  │
  │ GPIO 18  ●─────────┼─────────────────────────┤ SCK                  │
  │ GPIO 19  ●─────────┼─────────────────────────┤ MISO                 │
  │ GPIO 23  ●─────────┼─────────────────────────┤ MOSI                 │
  │ GPIO 5   ●─────────┼─────────────────────────┤ CSN                  │
  │ GPIO 4   ●─────────┼─────────────────────────┤ GDO0                 │
  │ GPIO 16  ●─────────┼─────────────────────────┤ GDO2 (optional)      │
  │ USB ◄── Laptop (Web Serial)                  │ ANT ●── SMA-Pigtail ─┼──► Groundplane-Antenne am Stativ
  └────────────────────┘                         └──────────────────────┘
```

```cpp
CC1101 radio = new Module(5, 4, RADIOLIB_NC, 16);
```

Die Antenne sitzt **nicht** am Laptop auf dem Tisch, sondern über ein 1–2 m langes Koaxkabel (RG174 / RG58) oben auf dem Stativ. Das bringt mehr als jede Leistungsstufe.

---

## 3. Drohnen-/Mobil-Knoten (Basis-Knoten + GPS)

Variante A (empfohlen): XIAO ESP32-S3 + CC1101 + u-blox NEO-6M.

```
   XIAO ESP32-S3                                  NEO-6M (GY-GPS6MV2)
  ┌────────────────────┐                         ┌──────────────────────┐
  │ 3V3  ●─────────────┼─────────────────────────┤ VCC                  │
  │ GND  ●─────────────┼─────────────────────────┤ GND                  │
  │ D4  (MCU RX) ●─────┼─────────────────────────┤ TX                   │
  │ D5  (MCU TX) ●─────┼─────────────────────────┤ RX  (optional)       │
  │                    │                         │ Patch-Antenne ↑ oben │
  │ D7/D8/D9/D10/D2/D3 ── CC1101 wie Abschnitt 1 └──────────────────────┘
  └────────────────────┘
```

Warum D4/D5 und nicht D6/D7 (die Standard-UART des XIAO)? `D7` ist schon CSN des CC1101. Der ESP32-S3 kann die UART auf beliebige Pins legen:

```cpp
#include <TinyGPSPlus.h>
TinyGPSPlus gps;
void setup() {
  Serial1.begin(9600, SERIAL_8N1, D4 /*RX*/, D5 /*TX*/);
}
void loop() {
  while (Serial1.available()) gps.encode(Serial1.read());
}
```

- `D4`/`D5` sind auf dem XIAO als I2C (SDA/SCL) beschriftet, werden hier aber nicht für I2C gebraucht.
- Der NEO-6M-Breakout hat einen eigenen 3,3-V-Regler. An 3V3 läuft er in der Regel trotzdem, weil der Regler wenig Spannung verliert. Falls er nicht startet: Modul mit direktem 3,3-V-Eingang nehmen oder im USB-Betrieb an `5V`. **Den GPS-TX-Pegel vorher messen**, er muss bei 3,3 V liegen.
- Variante B ohne GPS-Modul: Handy-GPS per Whisper-BLE über ein Sense-Board (Tag 2, siehe Plan).

---

## 4. Sense-Board mit CC1101 (Tag 2, optional)

XIAO nRF52840 Sense und XIAO MG24 Sense haben die gleiche `D0`–`D10`-Beschriftung, deshalb gilt die Tabelle aus Abschnitt 1 unverändert.
Die IMU (LSM6DS3TR-C) sitzt auf der Platine an einem internen I2C-Bus und belegt keine der äußeren Pins.

Unterschiede zum ESP32:
- Andere Arduino-Cores (Seeed nRF52 bzw. Silicon Labs). RadioLib läuft dort, aber `mbedTLS` aus dem ESP32 gibt es so nicht. Die Krypto-Schicht der Firmware muss abstrahiert sein.
- UART lässt sich nicht so frei legen wie beim ESP32. GPS deshalb nur am ESP32-Knoten.

---

## 5. Optional: nRF24L01 als 2,4-GHz-Fallback

Nur bauen, wenn der Dual-Band-Fallback mit eigener Hardware gezeigt werden soll. Sonst übernimmt das eingebaute 2,4-GHz-Radio der MCU.
Teilt sich den SPI-Bus mit dem CC1101, braucht aber eigene CS- und CE-Leitungen.

```
   XIAO                        nRF24L01(+)
   3V3  ──┬── 10µF ──┐──────── VCC   (Pflicht: Elko direkt am Modul, sonst Abstürze beim Senden)
   GND  ──┴──────────┘──────── GND
   D8   ────────────────────── SCK   (gemeinsam mit CC1101)
   D9   ────────────────────── MISO  (gemeinsam)
   D10  ────────────────────── MOSI  (gemeinsam)
   D1   ────────────────────── CSN   (eigenes CS)
   D0   ────────────────────── CE
   (IRQ nicht angeschlossen)
```

Bei zwei Funkmodulen an einem Bus müssen **beide CS-Leitungen** im Setup auf HIGH gesetzt werden, bevor eins der Module initialisiert wird.

---

## 6. Strombudget (Schätzung, am Knoten nachmessen)

| Verbraucher | Strom |
|---|---|
| ESP32-S3, CPU aktiv, WLAN aus | 30–60 mA |
| CC1101 RX | ca. 15 mA |
| CC1101 TX bei +10 dBm | ca. 30 mA (nur während der Pakete) |
| NEO-6M | ca. 45 mA |
| **Relais gesamt** | **ca. 60–100 mA → 1000 mAh ≈ 10 h** |
| **Drohnen-Knoten mit GPS** | **ca. 100–150 mA → 1000 mAh ≈ 6–8 h** |

Das reicht für einen Demo-Tag. Light-Sleep zwischen Paketen ist für den Hackathon nicht nötig.
