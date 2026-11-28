// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  RECEIVER  (board 2)
//  Always listening (interrupt mode): prints each message with signal strength (RSSI)
//  and link quality (LQI). No packets are missed while printing.
//  Library: "RadioLib" by Jan Gromes, version 8.x (install from Library Manager)
//
//  Works on ESP32, ESP8266 (NodeMCU) and Arduino Nano: pins are chosen automatically.
//  IMPORTANT: the CC1101 is 3.3 V only. ESP32 / ESP8266: wire directly.
//  Nano only: CSN, SCK and MOSI go through a divider (1 kOhm series + 2 kOhm to GND).
// ===============================================================

#include <RadioLib.h>

// ----- Pins: chosen automatically for your board -----
#if defined(ESP32)
  // ESP32 DevKit (WROOM-32): 3.3 V, wire directly
  // SCK = GPIO18, MISO = GPIO19, MOSI = GPIO23 (used by SPI automatically)
  const uint8_t PIN_CSN  = 5;    // module pin 4
  const uint8_t PIN_GDO0 = 4;    // module pin 3
  const uint8_t PIN_GDO2 = 16;   // module pin 8
#elif defined(ESP8266)
  // ESP8266 (NodeMCU or ideaspark board with OLED): 3.3 V, wire directly
  // ideaspark OLED board: the screen also uses D5 and D6, so the screen is NOT used here
  // SCK = D5, MISO = D6, MOSI = D7 (used by SPI automatically)
  // Never use the SK/SO/SC/S1/S2/S3 pins: they belong to the flash chip
  const uint8_t PIN_CSN  = D8;   // module pin 4
  const uint8_t PIN_GDO0 = D1;   // module pin 3
  const uint8_t PIN_GDO2 = D2;   // module pin 8
#else
  // Arduino Nano: 5 V -> CSN, SCK, MOSI need a divider (1 kOhm series + 2 kOhm to GND)
  // SCK = D13 (divider), MOSI = D11 (divider), MISO = D12 (direct)
  const uint8_t PIN_CSN  = 10;   // module pin 4 (through divider)
  const uint8_t PIN_GDO0 = 2;    // module pin 3
  const uint8_t PIN_GDO2 = 3;    // module pin 8
#endif

// ----- Radio parameters (must be the SAME on both boards) -----
// RadioLib 8.x style: values in Hz and bps
const uint32_t RADIO_FREQUENCY_HZ  = 434400000;  // 434.40 MHz: inside the EU band, away from busy 433.92
const uint32_t RADIO_BITRATE_BPS   = 4800;       // 4.8 kbps (25 bps - 600 kbps). Lower = longer range
const uint32_t RADIO_FREQ_DEV_HZ   = 20000;      // 20 kHz FSK deviation: more robust to crystal offset
const uint32_t RADIO_RX_BW_HZ      = 162000;     // 162 kHz receiver filter (58, 68, 81, 102, 116, 135, 162, 203 ... kHz)
const int8_t   TX_POWER_DBM        = 0;          // not used for receiving, but part of the settings
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble: receiver has time to lock (16, 24, 32, 48, 64, 96, 128, 192)

// ----- Message: 6 bytes (same layout as the transmitter) -----
struct Message {
  uint8_t  nodeId;
  uint8_t  messageType;
  uint16_t counter;
  uint16_t value;
} __attribute__((packed));

// CSN, GDO0, RESET (not used), GDO2
CC1101 radio = new Module(PIN_CSN, PIN_GDO0, RADIOLIB_NC, PIN_GDO2);

ConfigFSK_t radioConfig;   // all radio settings, given to radio.begin()

Message  inMessage;
uint16_t receivedCount = 0;
uint16_t crcErrorCount = 0;
uint16_t lastCounter   = 0;
uint16_t lostCount     = 0;
bool     firstMessage  = true;

volatile bool packetFlag = false;   // set by the interrupt when a packet has arrived

// ---------------------------------------------------------------
// Interrupt: GDO0 goes HIGH at the end of each packet -> just set a flag
// ---------------------------------------------------------------
#if defined(ESP32) || defined(ESP8266)
IRAM_ATTR
#endif
void onPacketReceived() {
  packetFlag = true;
}

// ---------------------------------------------------------------
// Step 0: put the radio parameters into the settings struct
// ---------------------------------------------------------------
void fillRadioConfig() {
  radioConfig.frequency          = RADIO_FREQUENCY_HZ;
  radioConfig.bitRate            = RADIO_BITRATE_BPS;
  radioConfig.frequencyDeviation = RADIO_FREQ_DEV_HZ;
  radioConfig.receiverBandwidth  = RADIO_RX_BW_HZ;
  radioConfig.power              = TX_POWER_DBM;
  radioConfig.preambleLength     = RADIO_PREAMBLE_BITS;
}

// ---------------------------------------------------------------
// Step 1: start the radio with the same frequency as the transmitter
// ---------------------------------------------------------------
bool setupRadio() {
  fillRadioConfig();
  int16_t state = radio.begin(radioConfig);
  if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Radio start failed, code ");
    Serial.println(state);
    return false;
  }
  radio.setGdo0Action(onPacketReceived, RISING);   // call onPacketReceived() at the end of each packet
  return startListening();
}

// ---------------------------------------------------------------
// Step 1b: put the radio in receive mode (it keeps listening by itself)
// ---------------------------------------------------------------
bool startListening() {
  int16_t state = radio.startReceive();
  if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Start receive failed, code ");
    Serial.println(state);
    return false;
  }
  return true;
}

// ---------------------------------------------------------------
// Step 2: read the packet that has arrived
// ---------------------------------------------------------------
int16_t readMessage() {
  return radio.readData((uint8_t*)&inMessage, sizeof(inMessage));
}

// ---------------------------------------------------------------
// Step 3: count lost messages (gap in the counter numbers)
// ---------------------------------------------------------------
void checkLostMessages() {
  if (!firstMessage) {
    uint16_t expected = lastCounter + 1;
    if (inMessage.counter > expected) {
      lostCount = lostCount + (inMessage.counter - expected);
    }
  }
  lastCounter  = inMessage.counter;
  firstMessage = false;
}

// ---------------------------------------------------------------
// Step 4: show the message + signal quality
// ---------------------------------------------------------------
void printMessage() {
  float   rssiDbm = radio.getRSSI();   // signal strength (dBm): closer to 0 = stronger
  uint8_t lqi     = radio.getLQI();    // link quality: lower = better

  Serial.print("Got from node ");
  Serial.print(inMessage.nodeId);
  Serial.print("  #");
  Serial.print(inMessage.counter);
  Serial.print("  value=");
  Serial.print(inMessage.value);
  Serial.print("  RSSI=");
  Serial.print(rssiDbm);
  Serial.print(" dBm  LQI=");
  Serial.print(lqi);
  Serial.print("   received=");
  Serial.print(receivedCount);
  Serial.print(" lost=");
  Serial.print(lostCount);
  Serial.print(" crcErr=");
  Serial.println(crcErrorCount);
}

void setup() {
  Serial.begin(115200);
  delay(1000);                    // wait for the big capacitor to charge

  if (!setupRadio()) {
    Serial.println("Check wiring, 3.3 V power and the capacitor (Nano: also the dividers).");
    while (true) {
      // stop here
    }
  }
  Serial.println("CC1101 receiver ready. Waiting...");
}

void loop() {
  if (!packetFlag) {
    return;                      // nothing new yet: the radio keeps listening by itself
  }
  packetFlag = false;

  int16_t state = readMessage();

  if (state == RADIOLIB_ERR_NONE) {
    receivedCount++;
    checkLostMessages();
    printMessage();
  } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
    crcErrorCount++;
    Serial.println("Packet damaged (CRC error)");
  } else {
    Serial.print("Read failed, code ");
    Serial.println(state);
  }

  startListening();              // listen again for the next packet
}
