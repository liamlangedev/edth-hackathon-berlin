# 433 MHz sound alarm link with ACK (EDTH Berlin)

**Status: working.** On 28 Nov 2026 a sound on the transmitter sent message #1, the receiver took it, and the ACK came back.

## What it does

- A NodeMCU (ESP8266) with a CC1101 433 MHz radio and a sound sensor watches for sound.
- When the sound level goes above the threshold, it sends a numbered message.
- It waits for an ACK from the receiver. It retries up to 5 times and prints `CONFIRMED` or `NOT CONFIRMED`.
- An ESP32 with a CC1101 receives the message, prints it, and sends the ACK.
- A repeated message is ACKed again but not counted twice.

## Hardware

| Part | Transmitter | Receiver |
|---|---|---|
| Board | NodeMCU (ESP8266, ESP-12E) | ESP32 Dev Module |
| Radio | CC1101 (Ebyte E07-M1101D), 3.3 V only | CC1101 (Ebyte E07-M1101D), 3.3 V only |
| Sound sensor | VCC to 3V3, GND to GND, AO to A0 | not used |

### Wiring: NodeMCU transmitter to CC1101

| CC1101 | NodeMCU |
|---|---|
| VCC | 3V3 |
| GND | GND |
| CSN | D8 |
| GDO0 | D1 |
| GDO2 | D2 |
| SCK | D5 |
| MOSI | D7 |
| MISO | D6 |

### Wiring: ESP32 receiver to CC1101

| CC1101 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| CSN | GPIO 5 |
| GDO0 | GPIO 4 |
| GDO2 | GPIO 16 |
| SCK | GPIO 18 |
| MOSI | GPIO 23 |
| MISO | GPIO 19 |

**Note:** The NodeMCU has no GPIO 34. The sound sensor is only on the transmitter, on A0 (analog). The digital DO pin is not used.

## Radio settings

- Frequency: 434.40 MHz
- Bit rate: 4.8 kbps
- Frequency deviation: 20 kHz
- RX bandwidth: 162 kHz
- TX power: 10 dBm
- Preamble: 64 bits
- Library: RadioLib 8.x

## Message format

Six bytes, packed:

| Field | Type | Meaning |
|---|---|---|
| nodeId | uint8 | Sender ID (transmitter = 1, receiver = 2) |
| messageType | uint8 | 1 = DATA, 2 = ACK |
| counter | uint16 | Message number. The ACK must return the same number. |
| value | uint16 | Payload |

## Timing

- Sound threshold: analog level above **50** on A0 (`SOUND_THRESHOLD`). Quiet room readings were about 40 to 41.
- ACK wait: 1500 ms
- Max tries: 5
- Cooldown after a sent message: 3000 ms

## Test result (28 Nov 2026)

Transmitter serial monitor (NodeMCU, COM4, 115200 baud):

```
Sound #1
  try 1
CONFIRMED: receiver took the message
```

Receiver serial monitor (ESP32, COM10, 115200 baud):

```
TAKEN: node 1 sound #1 value=14 RSSI=-67.50 dBm LQI=9
```

Screenshot: `serial-monitor.png` (to be added)

## Files

- `433MHz_TRANSMITTER_SOUND_ACK/433MHz_TRANSMITTER_SOUND_ACK.ino`: sound-triggered sender with ACK retries (NodeMCU)
- `433MHz_RECEIVER_ACK/433MHz_RECEIVER_ACK.ino`: receiver that prints each message and sends ACKs (ESP32)

## How to test

1. Flash the receiver to the ESP32. Open its serial monitor at 115200 baud. Wait for `Receiver with ACK ready. Waiting...`.
2. Flash the transmitter to the NodeMCU. Open its serial monitor at 115200 baud.
3. Make a sound near the sensor. The transmitter should print `Sound #N`, `try 1`, and `CONFIRMED`. The receiver should print `TAKEN`.

## Notes

- Before connecting AO to A0, check that the NodeMCU board has a voltage divider on A0. Without one, A0 takes only about 1 V.
- The comment next to `SOUND_THRESHOLD` still says "quiet is about 15". Quiet readings are now about 40. Adjust the threshold if the transmitter triggers without sound.
