// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  BASE STATION (node 3)
//  Board: TTGO ESP32 (ESP32 Dev Module). The CC1101 is 3.3 V only.
//  What it does:
//    1. Listens for requests from the receiver (node 2).
//    2. Sends an ACK back, so the receiver stops retrying.
//    3. Prints the request on the Serial Monitor (115200 baud).
//  No Wi-Fi and no web server.
//  A repeated request is ACKed again, but it is not counted twice.
//  Library: "RadioLib" by Jan Gromes, version 8.x
// ===============================================================

#include <RadioLib.h>

// ----- Pins (this TTGO board: the OLED uses GPIO 4, 15 and 16, so we avoid them) -----
const uint8_t PIN_CSN  = 5;    // module pin 4
const uint8_t PIN_GDO0 = 17;   // module pin 3
const uint8_t PIN_GDO2 = 21;   // module pin 8

// ----- Radio parameters (must be the SAME on all boards) -----
const uint32_t RADIO_FREQUENCY_HZ  = 434400000;  // 434.40 MHz
const uint32_t RADIO_BITRATE_BPS   = 4800;       // 4.8 kbps
const uint32_t RADIO_FREQ_DEV_HZ   = 20000;      // 20 kHz FSK deviation
const uint32_t RADIO_RX_BW_HZ      = 162000;     // 162 kHz receiver filter
const int8_t   TX_POWER_DBM        = 10;         // 10 dBm, used for the ACK
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble

// ----- Station settings -----
const uint8_t NODE_ID          = 3;   // this board: base station
const uint8_t RECEIVER_NODE_ID = 2;   // the receiver that sends us the requests
const uint8_t TYPE_DATA        = 1;
const uint8_t TYPE_ACK         = 2;

// ----- Message: 6 bytes (same layout on every board) -----
struct Message {
  uint8_t  nodeId;        // who sends
  uint8_t  messageType;   // TYPE_DATA or TYPE_ACK
  uint16_t counter;       // message number
  uint16_t value;         // data
} __attribute__((packed));

// CSN, GDO0, RESET (not used), GDO2
CC1101 radio = new Module(PIN_CSN, PIN_GDO0, RADIOLIB_NC, PIN_GDO2);

ConfigFSK_t radioConfig;

Message  inMessage;     // last packet read from the radio
Message  outMessage;    // packet we send

// ----- Memory: the last request -----
bool     haveRequest  = false;
uint8_t  lastFromNode = 0;
uint16_t lastCounter  = 0;
uint16_t lastValue    = 0;
float    lastRssiDbm  = 0;
uint8_t  lastLqi      = 0;
uint16_t requestCount = 0;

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

// Send an ACK with the counter number of the request we took, then listen again
void sendAck(uint16_t counterValue) {
  outMessage.nodeId      = NODE_ID;
  outMessage.messageType = TYPE_ACK;
  outMessage.counter     = counterValue;
  outMessage.value       = 0;
  radio.transmit((uint8_t*)&outMessage, sizeof(outMessage));
  packetFlag = false;     // ignore the interrupt caused by our own packet
  startListening();
}

// Keep the request in memory
void saveRequest(float rssiDbm, uint8_t lqi) {
  haveRequest  = true;
  lastFromNode = inMessage.nodeId;
  lastCounter  = inMessage.counter;
  lastValue    = inMessage.value;
  lastRssiDbm  = rssiDbm;
  lastLqi      = lqi;
  requestCount++;
}

void printRequest() {
  Serial.print("REQUEST from node ");
  Serial.print(lastFromNode);
  Serial.print("  sound #");
  Serial.print(lastCounter);
  Serial.print("  value=");
  Serial.print(lastValue);
  Serial.print("  RSSI=");
  Serial.print(lastRssiDbm);
  Serial.print(" dBm  LQI=");
  Serial.print(lastLqi);
  Serial.print("   total=");
  Serial.println(requestCount);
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
  Serial.println("Base station ready. Listening for requests...");
}

void loop() {
  if (!packetFlag) {
    return;
  }
  packetFlag = false;

  int16_t state = radio.readData((uint8_t*)&inMessage, sizeof(inMessage));

  if (state == RADIOLIB_ERR_NONE &&
      inMessage.messageType == TYPE_DATA &&
      inMessage.nodeId == RECEIVER_NODE_ID) {
    float   rssiDbm = radio.getRSSI();   // read these before we send anything
    uint8_t lqi     = radio.getLQI();

    bool isRepeat = haveRequest && inMessage.counter == lastCounter;

    if (isRepeat) {
      Serial.print("Repeat of #");
      Serial.print(inMessage.counter);
      Serial.println(" - ACK again, not counted again");
      sendAck(inMessage.counter);
    } else {
      saveRequest(rssiDbm, lqi);
      printRequest();
      sendAck(lastCounter);
    }
  } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
    Serial.println("Packet damaged (CRC error), no ACK sent");
  }

  startListening();
}
