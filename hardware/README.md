# nRF24L01+ PA+LNA radio link (Arduino Nano)

First working radio link between two Arduino Nanos with nRF24L01+ PA+LNA modules (2.4 GHz).
Built and tested at EDTH Berlin, 28 Nov 2026. Part of the **challenge 02 (Offline Collaboration)** work: a radio link for when there is no Wi-Fi or mobile network.

![Wiring](wiring_nano_nrf24_pa_lna.svg)

## Files

| File | Board | What it does |
|---|---|---|
| `nrf24_transmitter/nrf24_transmitter.ino` | Nano 1 | Sends a 6-byte message every second and checks the ACK |
| `nrf24_receiver/nrf24_receiver.ino` | Nano 2 | Receives messages, prints them, counts lost messages |
| `wiring_nano_nrf24_pa_lna.svg` | — | Wiring diagram |

## Wiring (same on both boards)

| nRF24 pin | Arduino Nano |
|---|---|
| GND | GND |
| VCC | 3V3 |
| CE | D9 |
| CSN | D10 |
| SCK | D13 |
| MOSI | D11 |
| MISO | D12 |
| IRQ | not connected |

**Capacitor:** 4700 µF 16 V between VCC and GND, close to the module (+ leg to VCC, stripe to GND). 10–100 µF is enough if you have one.

### Module pinout (no labels on the board)

Front view: chips facing you, antenna pointing down, pins at the top. Pin 1 (GND) has the **square pad**.

| | Left | | | Right |
|---|---|---|---|---|
| Top row (board edge) | MISO | SCK | CE | **GND** (square pad) |
| Bottom row | IRQ | MOSI | CSN | **VCC** |

Check GND with a multimeter (continuity between the square-pad pin and the SMA connector metal) before powering.

## Radio settings (must match on both boards)

| Setting | Value |
|---|---|
| Library | `RF24` by TMRh20 (Arduino Library Manager) |
| Channel | 76 (2476 MHz, inside the EU 2.4 GHz band: use channels 0–83) |
| Address | `0xE8E8F0F0E1` |
| Data rate | 250 kbps (longest range) |
| Power | `RF24_PA_LOW` (needed when powering from the Nano 3V3 pin) |
| Retries | 5 × 15 |
| Receive pipe | 1 |

## Message format (6 bytes)

| Field | Type | Meaning |
|---|---|---|
| `nodeId` | `uint8_t` | Sender ID |
| `messageType` | `uint8_t` | Kind of message |
| `counter` | `uint16_t` | Message number (used to detect lost messages) |
| `value` | `uint16_t` | Data (seconds since start in this test) |

## How to run

1. Install the **RF24** library (TMRh20).
2. Upload `nrf24_transmitter` to Nano 1 and `nrf24_receiver` to Nano 2.
3. Open the Serial Monitor at **9600 baud** on both.
4. Keep the boards **1–2 m apart** (PA+LNA modules too close can saturate).

## Test result (28 Nov 2026)

- Transmitter: every message `DELIVERED (ACK)` once the receiver was running.
- Receiver: messages #126 to #156 received in order, **lost = 0**.
- The transmitter's early `fail` count is from messages sent before the receiver was started.

## Notes

- The Nano 3V3 pin is weak for the PA version (up to ~115 mA when sending). It works at `RF24_PA_LOW` with the big capacitor. For more power or range, use a separate 3.3 V regulator (AMS1117) from 5 V.
- `delay(1000)` at the start of `setup()` lets the big capacitor charge before the radio starts.
- The compiler may warn that the 64-bit address functions are deprecated. They still work.

## Next steps

- Two-way text messages.
- Store-and-forward: keep a message when there is no ACK and resend it later.
- Message ID + delivery status for the challenge 02 demo.
