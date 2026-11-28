// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  RECEIVER (node 2) with ACK and FORWARD
//  1. Takes each sound message from the sound station (node 1) and prints it.
//  2. Sends an ACK back, so the sound station can stop.
//  3. Forwards the message to the base station (node 3) and waits for its ACK.
//  A repeated message is not taken twice, but it is ACKed again.
//  Library: "RadioLib" by Jan Gromes, version 8.x
//  IMPORTANT: the CC1101 is 3.3 V only.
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

// ----- Radio parameters (must be the SAME on all boards) -----
const uint32_t RADIO_FREQUENCY_HZ  = 434400000;  // 434.40 MHz
const uint32_t RADIO_BITRATE_BPS   = 4800;       // 4.8 kbps
const uint32_t RADIO_FREQ_DEV_HZ   = 20000;      // 20 kHz FSK deviation
const uint32_t RADIO_RX_BW_HZ      = 162000;     // 162 kHz receiver filter
const int8_t   TX_POWER_DBM        = 10;         // 10 dBm
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble

// ----- Protocol settings -----
const uint8_t  NODE_ID        = 2;     // this board
const uint8_t  SOUND_NODE_ID  = 1;     // the sound station (transmitter)
const uint8_t  BASE_NODE_ID   = 3;     // the base station
const uint8_t  TYPE_DATA      = 1;
const uint8_t  TYPE_ACK       = 2;
const uint8_t  MAX_TRIES      = 5;
const uint16_t ACK_WAIT_MS    = 1500;

// ----- Message: 6 bytes (same layout on every board) -----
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
uint16_t receivedCount  = 0;
uint16_t crcErrorCount  = 0;
uint16_t lastCounter    = 0;
uint16_t lostCount      = 0;
uint16_t forwardedCount = 0;
bool     firstMessage   = true;
bool     lastForwardOk  = true;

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

// Send one packet with our node ID, then listen again
bool sendPacket(uint8_t messageType, uint16_t counterValue, uint16_t dataValue) {
  outMessage.nodeId      = NODE_ID;
  outMessage.messageType = messageType;
  outMessage.counter     = counterValue;
  outMessage.value       = dataValue;
  int16_t state = radio.transmit((uint8_t*)&outMessage, sizeof(outMessage));
  packetFlag = false;     // ignore the interrupt caused by our own packet
  startListening();
  return state == RADIOLIB_ERR_NONE;
}

// Wait for an ACK from one station with the same counter number
bool waitForAck(uint8_t fromNode, uint16_t counterValue) {
  unsigned long start = millis();
  while (millis() - start < ACK_WAIT_MS) {
    if (packetFlag) {
      packetFlag = false;
      int16_t state = radio.readData((uint8_t*)&inMessage, sizeof(inMessage));
      if (state == RADIOLIB_ERR_NONE &&
          inMessage.messageType == TYPE_ACK &&
          inMessage.nodeId == fromNode &&
          inMessage.counter == counterValue) {
        return true;
      }
      startListening();
    }
  }
  return false;
}

// Send the message to the base station and wait for its ACK
bool forwardToBase(uint16_t counterValue, uint16_t dataValue) {
  Serial.print("  forward #");
  Serial.print(counterValue);
  Serial.print(" to base station (node ");
  Serial.print(BASE_NODE_ID);
  Serial.println(")");
  for (uint8_t attempt = 1; attempt <= MAX_TRIES; attempt++) {
    Serial.print("  try ");
    Serial.println(attempt);
    if (sendPacket(TYPE_DATA, counterValue, dataValue) &&
        waitForAck(BASE_NODE_ID, counterValue)) {
      forwardedCount++;
      Serial.println("  FORWARDED: base station took it");
      return true;
    }
  }
  Serial.println("  NOT FORWARDED after all tries");
  return false;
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
  Serial.print(" forwarded=");
  Serial.print(forwardedCount);
  Serial.print(" lost=");
  Serial.print(lostCount);
  Serial.print(" crcErr=");
  Serial.println(crcErrorCount);
}

void setup() {
  Serial.begin(115200);
  delay(1000);                    // wait for the capacitor to charge

  if (!setupRadio()) {
    Serial.println("Check wiring and 3.3 V power.");
    while (true) {
      // stop here
    }
  }
  Serial.println("Receiver with ACK and forward ready. Waiting...");
}

void loop() {
  if (!packetFlag) {
    return;
  }
  packetFlag = false;

  int16_t state = radio.readData((uint8_t*)&inMessage, sizeof(inMessage));

  if (state == RADIOLIB_ERR_NONE &&
      inMessage.messageType == TYPE_DATA &&
      inMessage.nodeId == SOUND_NODE_ID) {
    float    rssiDbm      = radio.getRSSI();   // read these before we send anything
    uint8_t  lqi          = radio.getLQI();
    uint16_t counterValue = inMessage.counter;
    uint16_t dataValue    = inMessage.value;

    if (!firstMessage && counterValue == lastCounter) {
      Serial.print("Duplicate #");
      Serial.print(counterValue);
      Serial.println(" - ACK again, not taken twice");
      sendPacket(TYPE_ACK, counterValue, 0);
      if (!lastForwardOk) {
        lastForwardOk = forwardToBase(counterValue, dataValue);
      }
    } else {
      receivedCount++;
      checkLostMessages();
      printMessage(rssiDbm, lqi);
      sendPacket(TYPE_ACK, counterValue, 0);   // tell the sound station we took it
      lastForwardOk = forwardToBase(counterValue, dataValue);
    }
  } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
    crcErrorCount++;
    Serial.println("Packet damaged (CRC error), no ACK sent");
  }

  startListening();
}
