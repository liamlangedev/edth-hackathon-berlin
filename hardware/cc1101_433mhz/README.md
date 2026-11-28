# CC1101 433 MHz radio link (ESP8266 → ESP32)

First working CC1101 link for the mesh in [docs/plan.md](../../docs/plan.md).
Board 1 sends a small message every second. Board 2 receives it, prints signal strength and counts lost messages.
Built and tested at EDTH Berlin, 28 Nov 2026.

Our CC1101 modules (Ebyte E07-M1101D) are tuned for **433 MHz**, not 868 MHz.
So we use the 433 MHz band, as described in [hardware/README.md, section 2.1](../README.md).

## Test result

| | Value |
|---|---|
| Received | 50 of 50 |
| Lost | 0 |
| CRC errors | 0 |
| Signal (RSSI) | about −65 dBm (boards on the same table) |

## Files

| File | Board | What it does |
|---|---|---|
| [cc1101_transmitter/cc1101_transmitter.ino](cc1101_transmitter/cc1101_transmitter.ino) | Board 1: ESP8266 ideaspark (with OLED) | Sends a 6-byte message every second |
| [cc1101_receiver/cc1101_receiver.ino](cc1101_receiver/cc1101_receiver.ino) | Board 2: ESP32 DevKit (WROOM-32D) | Receives with an interrupt on GDO0, prints RSSI/LQI, counts lost and CRC errors |
| [wiring_esp8266_cc1101_transmitter.svg](wiring_esp8266_cc1101_transmitter.svg) | Board 1 | Wiring diagram |
| [wiring_esp32_cc1101_receiver.svg](wiring_esp32_cc1101_receiver.svg) | Board 2 | Wiring diagram |

Both sketches also run on ESP32, ESP8266 and Arduino Nano. The pins are chosen automatically with `#if defined(ESP32)` / `ESP8266`.

## Wiring

![Transmitter wiring](wiring_esp8266_cc1101_transmitter.svg)

![Receiver wiring](wiring_esp32_cc1101_receiver.svg)

| CC1101 pin (E07-M1101D) | ESP8266 (board 1) | ESP32 (board 2) |
|---|---|---|
| 1 GND | GND | GND |
| 2 VCC | 3V3 | 3V3 |
| 3 GDO0 | D1 | GPIO 4 |
| 4 CSN | D8 | GPIO 5 |
| 5 SCK | D5 | GPIO 18 |
| 6 MOSI | D7 | GPIO 23 |
| 7 MISO / GDO1 | D6 | GPIO 19 |
| 8 GDO2 | D2 | GPIO 16 |

- **3.3 V only.** 5 V destroys the CC1101.
- Put a capacitor (10–100 µF) between VCC and GND, close to the module.
- ESP32 pins are the same as the ground station in [wiring.md](../wiring.md), section 2.
- ESP8266 ideaspark board: the OLED also uses D5/D6, so the screen is not used in this sketch.
- Arduino Nano only: CSN, SCK and MOSI need a divider (1 kΩ series + 2 kΩ to GND).

## Radio settings (must be the same on both boards)

| Setting | Value | Why |
|---|---|---|
| Frequency | 434.40 MHz | Inside the EU band 433.05–434.79 MHz, away from the busy 433.92 MHz |
| Bit rate | 4.8 kbps | Slow = longer range |
| FSK deviation | 20 kHz | Tolerates crystal offset between modules |
| RX bandwidth | 162 kHz | Wide enough for deviation + offset |
| TX power | 10 dBm | Maximum of the module |
| Preamble | 64 bits (8 bytes) | See lesson below |

## How to run

1. Arduino IDE → Library Manager → install **RadioLib** (version 8.x).
2. Board 1: open `cc1101_transmitter`, select *NodeMCU 1.0 (ESP-12E Module)*, upload.
3. Board 2: open `cc1101_receiver`, select *ESP32 Dev Module*, upload.
4. Open the Serial Monitor of board 2 at **115200 baud**. You should see:

```
Got from node 1  #64  value=67  RSSI=-67.50 dBm  LQI=14   received=50 lost=0 crcErr=0
```

`Radio start failed, code -2` means the chip is not found: check MISO/MOSI and CSN.

## Lesson learned: preamble length

With a 16-bit preamble we lost 80–90 % of the messages.
RadioLib sets the CC1101 *preamble quality threshold* from the preamble length. With 16 bits the receiver asked for more good preamble bits than the transmitter sent, so most packets were ignored.
With a **64-bit preamble** on both boards: 0 lost.

## Next steps

- Two-way messages (each board sends and receives).
- Store-and-forward relay for the mesh.
- Move to the XIAO ESP32-S3 pins from [wiring.md](../wiring.md), section 1.
