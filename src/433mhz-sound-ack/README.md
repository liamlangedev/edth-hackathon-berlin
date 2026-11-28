# 433 MHz alarm chain with ACK: 3 ESP boards (EDTH Berlin)

**Status: working (28 Nov 2026).** A sound is detected on node 1, node 2 confirms and forwards it, node 3 (base station) confirms it, prints it on the serial monitor, and (web version) shows it on a web page with a history.

```mermaid
flowchart LR
  A["Node 1<br/>NodeMCU + sound sensor"] -- "DATA (433 MHz)" --> B["Node 2<br/>ESP32 receiver / relay"]
  B -- "ACK" --> A
  B -- "DATA forwarded" --> C["Node 3<br/>TTGO ESP32 base station"]
  C -- "ACK" --> B
  C --> D["USB serial monitor"]
  C -. "web version" .-> E["Web page in Chrome<br/>(same Wi-Fi)"]
```

## What each node does

| Node | Board | Job |
|---|---|---|
| 1 | NodeMCU (ESP8266) + CC1101 + sound sensor | Watches the sound level on A0. Above the threshold it sends a numbered message and waits for an ACK from node 2. Up to 5 tries. Prints `CONFIRMED` or `NOT CONFIRMED`. |
| 2 | ESP32 Dev Module + CC1101 | Accepts DATA only from node 1. Sends an ACK back, then forwards the message to node 3 and waits for its ACK (up to 5 tries). Prints `TAKEN`, then `FORWARDED: base station took it`. |
| 3 | TTGO ESP32 + CC1101 | Accepts DATA only from node 2. Sends an ACK back, keeps the last request and prints it on the serial monitor (`REQUEST from node 2 ...`). Serial-only version: no Wi-Fi. The web version (see below) also serves a web page. |

A repeated message is ACKed again but not counted twice. If node 2 took a message but could not forward it, a repeat from node 1 makes node 2 try to forward it again.

## Base station web page (node 3, web version)

The sketch `433MHz_BASE_STATION_WEB/` is the serial base station plus a small web page. It **joins your existing Wi-Fi** (it does not make its own hotspot) and shows the same information as the serial monitor.

What the page shows (it refreshes every 2 seconds):

- requests taken and running time
- the last alarm: node, sound number, value, RSSI, LQI
- a table with the last 10 requests, newest first

How to use it:

1. Open `433MHz_BASE_STATION_WEB.ino` and set your Wi-Fi name and password in `HOME_SSID` and `HOME_PASSWORD`. **Do not commit your real Wi-Fi password.** The sketch in this repo has placeholders.
2. Use a **2.4 GHz** network. The ESP32 does not connect to 5 GHz.
3. Flash node 3 (TTGO). Open the serial monitor at 115200 baud. It prints `Wi-Fi connected. Open this in Chrome: http://<IP>`.
4. Open that address in Chrome on a computer or phone on the same Wi-Fi.
5. Make a sound near the sensor. A new row appears on the page.

Notes:

- The IP address can change after each restart (opening the serial monitor restarts the ESP32). Read it again from the monitor.
- If the Wi-Fi is lost, the board retries every 10 seconds. The radio keeps working while it waits.
- Tested on 28 Nov 2026 with the Windows Mobile Hotspot of the PC (addresses 192.168.137.x).
- The serial-only sketch `433MHz_BASE_STATION_ESP32/` stays as the safe backup. It has no Wi-Fi code.

## Hardware

- CC1101 module: Ebyte E07-M1101D, 433 MHz, **3.3 V only**. Connect the antenna before powering the board.
- Library: RadioLib 8.x.
- Serial monitor: 115200 baud on all boards.

CC1101 module pins: 1 GND, 2 VCC, 3 GDO0, 4 CSN, 5 SCK, 6 MOSI, 7 MISO, 8 GDO2.

### Node 1: NodeMCU (ESP8266, "NodeMCU 1.0 ESP-12E")

| CC1101 | NodeMCU |
|---|---|
| GND | GND |
| VCC | 3V3 |
| GDO0 | D1 |
| CSN | D8 |
| SCK | D5 |
| MOSI | D7 |
| MISO | D6 |
| GDO2 | D2 |

Sound sensor: VCC to 3V3, GND to GND, AO to A0. The digital DO pin is not used.
On the NodeMCU never use the pins SK, SO, SC, S1, S2, S3: they connect to the flash memory.

### Node 2: ESP32 Dev Module

| CC1101 | ESP32 |
|---|---|
| GND | GND |
| VCC | 3V3 |
| GDO0 | GPIO 4 |
| CSN | GPIO 5 |
| SCK | GPIO 18 |
| MOSI | GPIO 23 |
| MISO | GPIO 19 |
| GDO2 | GPIO 16 |

### Node 3: TTGO ESP32 (board "ESP32 Dev Module")

![Base station wiring](images/wiring-base-station.svg)

| CC1101 | TTGO |
|---|---|
| GND | GND |
| VCC | **VCC pin** (measured 3.3 V, see below) |
| GDO0 | GPIO 17 |
| CSN | GPIO 5 |
| SCK | GPIO 18 |
| MOSI | GPIO 23 |
| MISO | GPIO 19 |
| GDO2 | GPIO 21 |

The OLED on this board uses GPIO 4, 15 and 16, so those pins are not used for the radio.

**Power on the TTGO.** This board has no pin labelled 3V3. We measured the voltage on its VCC pin before connecting the radio: VCC to 1 kOhm to GPIO 34, GPIO 34 to 2 kOhm to GND, then read the raw ADC value. The reading was steady at 2512 (a 5 V pin would read about 3500 to 4095), so VCC is 3.3 V on this board. **Check your own board the same way. On other ESP32 boards (for example the MiniKit) the pin labelled VCC is 5 V and will destroy the CC1101.**

**Capacitor.** Put a 10 uF capacitor across the module's VCC and GND, close to the module (long leg, +, to VCC).

**Optional series resistor.** A 5.1 **ohm** resistor in series on the VCC wire is optional. It is ohm, not kilo-ohm: the CC1101 draws 15 to 30 mA, and a 5.1 kOhm resistor leaves the module without power. That gives `Radio start failed, code -2` (chip not found).

## Radio settings (the same on all boards)

- Frequency: 434.40 MHz
- Bit rate: 4.8 kbps, FSK, deviation 20 kHz
- RX bandwidth: 162 kHz
- TX power: 10 dBm
- Preamble: 64 bits

## Message format

Six bytes, packed:

| Field | Type | Meaning |
|---|---|---|
| nodeId | uint8 | Sender: 1 = sound node, 2 = receiver, 3 = base station |
| messageType | uint8 | 1 = DATA, 2 = ACK |
| counter | uint16 | Message number. The ACK returns the same number. |
| value | uint16 | Payload |

## Timing

- Sound threshold: analog level above **50** on A0 (`SOUND_THRESHOLD`). Quiet readings were about 15 to 41, so about 60 may be safer if it triggers without sound. The comment in the transmitter sketch still says "quiet is about 15".
- ACK wait: 1500 ms, max tries: 5, cooldown after a sent message: 3000 ms.

## Test result (28 Nov 2026)

Base station serial monitor (TTGO, COM12, 115200 baud):

![Base station serial monitor](images/serial-monitor-base-station.png)

Receiver serial monitor (ESP32, COM10), for the last message:

```
forward #50 to base station (node 3)
  try 1
  FORWARDED: base station took it
```

The base station received 14 requests (`total=14`), with RSSI about -24 to -28 dBm because the boards were close together. The transmitter log was not captured in this screenshot.

## Files

- `433MHz_TRANSMITTER_SOUND_ACK/`: node 1, sound-triggered sender with ACK retries (NodeMCU)
- `433MHz_RECEIVER_ACK/`: node 2, receiver that ACKs node 1 and forwards to node 3 (ESP32)
- `433MHz_BASE_STATION_ESP32/`: node 3, base station that ACKs node 2 and prints the request (TTGO). Serial only, working backup.
- `433MHz_BASE_STATION_WEB/`: node 3, same as above plus a web page on your Wi-Fi (TTGO). Set your own Wi-Fi name and password first.
- `two-board-version/`: the first, simpler version (transmitter, receiver without forwarding). It worked on 28 Nov 2026 and is kept as a backup.

## How to run

1. Flash node 3, node 2 and node 1 (any order) and open each serial monitor at 115200 baud.
2. Node 3 should print `Base station ready. Listening for requests...`, node 2 `Receiver with ACK and forward ready. Waiting...`.
3. Make a sound near the sensor. Node 1 prints `CONFIRMED`, node 2 prints `TAKEN` then `FORWARDED`, node 3 prints `REQUEST from node 2 ...`.

## Notes and lessons

- **TTGO upload:** it needs download mode. Hold BOOT, tap EN, and keep holding BOOT until the IDE shows `Writing`. The IDE compiles first and then connects, so hold BOOT through the compile too. If you see `Wrong boot mode detected (0x17)`, try again. After the upload, close and reopen the serial monitor and tap EN to see the boot text.
- `Radio start failed, code -2`: the CC1101 does not answer on SPI. Check the radio power first (3.3 V, no big series resistor), then GND, CSN, MISO and the other wires.
- On the ESP32, `analogReadMilliVolts` returned 0 on the TTGO. Use the raw `analogRead` value.
- Before connecting AO to A0 on the NodeMCU, check that its A0 has a voltage divider. Without one, A0 takes only about 1 V.
- The base station exists in two versions: serial only (`433MHz_BASE_STATION_ESP32`) and with a web page (`433MHz_BASE_STATION_WEB`). Both use the same radio code and the same pins. Flash the serial one if you do not need Wi-Fi.
- Wi-Fi passwords never go to GitHub. Keep them only in your local copy of the sketch.
- Arduino IDE tip: for three boards, open three IDE windows (File > Open Recent opens a sketch in a new window). A new window starts on the last used port, so set Tools > Port for each one, then open its serial monitor.
