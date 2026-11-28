// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  RECEIVER with ACK
//  Takes each sound message, prints it with RSSI and LQI, and sends an ACK back.
//  A repeated message is not taken twice, but it is ACKed again,
//  so the transmitter can stop.
//  Library: "RadioLib" by Jan Gromes, version 8.x
//  Works on ESP32, ESP8266 (NodeMCU) and Arduino Nano: pins are chosen automatically.
//  IMPORTANT: the CC1101 is 3.3 V only. ESP32 / ESP8266: wire directly.
//  Nano only: CSN, SCK and MOSI go through a divider (1 kOhm series + 2 kOhm to GND).
// ===============================================================

#include <RadioLib.h>

// ----- Pins: chosen automatically for your board -----
#if defined(ESP32)
  const uint8_t PIN_CSN  = 5;    // module pin 4
  const uint8_t PIN_GDO0 = 4;    // module pin 3
  const uint8_t PIN_GDO2 = 16;   // module pin 8
#elif defined(ESP8266)
  const uint8_t PIN_CSN  = D8;   // module pin 4
  const uint8_t PIN_GDO0 = D1;   // module pin 3
  const uint8_t PIN_GDO2 = D2;   // module pin 8
#else
  const uint8_t PIN_CSN  = 10;   // module pin 4 (through divider)
  const uint8_t PIN_GDO0 = 2;    // module pin 3
  const uint8_t PIN_GDO2 = 3;    // module pin 8
#endif

// ----- Radio parameters (must be the SAME on both boards) -----
const uint32_t RADIO_FREQUENCY_HZ  = 434400000;  // 434.40 MHz
const uint32_t RADIO_BITRATE_BPS   = 4800;       // 4.8 kbps
const uint32_t RADIO_FREQ_DEV_HZ   = 20000;      // 20 kHz FSK deviation
const uint32_t RADIO_RX_BW_HZ      = 162000;     // 162 kHz receiver filter
const int8_t   TX_POWER_DBM        = 10;         // 10 dBm, used for the ACK
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble

// ----- Protocol settings -----
const uint8_t NODE_ID   = 2;     // this board
const uint8_t TYPE_DATA = 1;
const uint8_t TYPE_ACK  = 2;

// ----- Message: 6 bytes (same layout as the transmitter) -----
struct Message {
  uint8_t  nodeId;
  uint8_t  messageType;
  uint16_t counter;
  uint16_t value;
} __attribute__((packed));

// CSN, GDO0, RESET (not used), GDO2
CC1101 radio = new Module(PIN_CSN, PIN_GDO0, RADIOLIB_NC, PIN_GDO2);

ConfigFSK_t radioConfig;

Message  inMessage;
Message  outMessage;
uint16_t receivedCount = 0;
uint16_t crcErrorCount = 0;
uint16_t lastCounter   = 0;
uint16_t lostCount     = 0;
bool     firstMessage  = true;

volatile bool packetFlag = false;

// ---------------------------------------------------------------
// Interrupt: GDO0 goes HIGH at the end of each packet -> just set a flag
// ---------------------------------------------------------------
#if defined(ESP32) || defined(ESP8266)
IRAM_ATTR
#endif
void onPacketReceived() {
  packetFlag = true;
}

void fillRadioConfig() {
  radioConfig.frequency          = RADIO_FREQUENCY_HZ;
  radioConfig.bitRate            = RADIO_BITRATE_BPS;
  radioConfig.frequencyDeviation = RADIO_FREQ_DEV_HZ;
  radioConfig.receiverBandwidth  = RADIO_RX_BW_HZ;
  radioConfig.power              = TX_POWER_DBM;
  radioConfig.preambleLength     = RADIO_PREAMBLE_BITS;
}

bool startListening() {
  int16_t state = radio.startReceive();
  if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Start receive failed, code ");
    Serial.println(state);
    return false;
  }
  return true;
}

bool setupRadio() {
  fillRadioConfig();
  int16_t state = radio.begin(radioConfig);
  if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Radio start failed, code ");
    Serial.println(state);
    return false;
  }
  radio.setGdo0Action(onPacketReceived, RISING);
  return startListening();
}

// Send an ACK with the counter number of the message we took
void sendAck(uint16_t counterValue) {
  outMessage.nodeId      = NODE_ID;
  outMessage.messageType = TYPE_ACK;
  outMessage.counter     = counterValue;
  outMessage.value       = 0;
  radio.transmit((uint8_t*)&outMessage, sizeof(outMessage));
  packetFlag = false;     // ignore the interrupt caused by our own ACK
  startListening();
}

// Count lost messages (gap in the counter numbers)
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

void printMessage(float rssiDbm, uint8_t lqi) {
  Serial.print("TAKEN: node ");
  Serial.print(inMessage.nodeId);
  Serial.print("  sound #");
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
  Serial.println("Receiver with ACK ready. Waiting...");
}

void loop() {
  if (!packetFlag) {
    return;
  }
  packetFlag = false;

  int16_t state = radio.readData((uint8_t*)&inMessage, sizeof(inMessage));

  if (state == RADIOLIB_ERR_NONE && inMessage.messageType == TYPE_DATA) {
    float   rssiDbm = radio.getRSSI();   // read these before we send the ACK
    uint8_t lqi     = radio.getLQI();

    if (!firstMessage && inMessage.counter == lastCounter) {
      Serial.print("Duplicate #");
      Serial.print(inMessage.counter);
      Serial.println(" - ACK again, not taken twice");
    } else {
      receivedCount++;
      checkLostMessages();
      printMessage(rssiDbm, lqi);
    }
    sendAck(inMessage.counter);
  } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
    crcErrorCount++;
    Serial.println("Packet damaged (CRC error), no ACK sent");
  } else if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Read failed, code ");
    Serial.println(state);
  }

  startListening();
}
