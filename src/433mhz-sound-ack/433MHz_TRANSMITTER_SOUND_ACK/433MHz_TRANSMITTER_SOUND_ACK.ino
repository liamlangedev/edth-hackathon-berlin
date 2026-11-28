// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  TRANSMITTER with SOUND SENSOR and ACK
//  Sends a message ONLY when the sound sensor fires.
//  Waits for the receiver's ACK. Stops when the ACK arrives.
//  Retries up to MAX_TRIES. Prints CONFIRMED or NOT CONFIRMED.
//  Library: "RadioLib" by Jan Gromes, version 8.x
//  Works on ESP32, ESP8266 (NodeMCU) and Arduino Nano: pins are chosen automatically.
//  IMPORTANT: the CC1101 is 3.3 V only. ESP32 / ESP8266: wire directly.
//  Nano only: CSN, SCK and MOSI go through a divider (1 kOhm series + 2 kOhm to GND).
// ===============================================================

#include <RadioLib.h>

// ----- Pins: chosen automatically for your board -----
#if defined(ESP32)
  const uint8_t PIN_CSN      = 5;    // module pin 4
  const uint8_t PIN_GDO0     = 4;    // module pin 3
  const uint8_t PIN_GDO2     = 16;   // module pin 8
  const uint8_t PIN_SOUND_AO = 34;   // sound sensor AO (analog input, ADC pin)
#elif defined(ESP8266)
  const uint8_t PIN_CSN      = D8;   // module pin 4
  const uint8_t PIN_GDO0     = D1;   // module pin 3
  const uint8_t PIN_GDO2     = D2;   // module pin 8
  const uint8_t PIN_SOUND_AO = A0;   // sound sensor AO (analog, 0 to 1023)
#else
  const uint8_t PIN_CSN      = 10;   // module pin 4 (through divider)
  const uint8_t PIN_GDO0     = 2;    // module pin 3
  const uint8_t PIN_GDO2     = 3;    // module pin 8
  const uint8_t PIN_SOUND_AO = A0;   // sound sensor AO (analog, 0 to 1023)
#endif

const int      SOUND_THRESHOLD = 50; // analog level above this = sound (quiet is about 15)

// ----- Radio parameters (must be the SAME on both boards) -----
const uint32_t RADIO_FREQUENCY_HZ  = 434400000;  // 434.40 MHz
const uint32_t RADIO_BITRATE_BPS   = 4800;       // 4.8 kbps
const uint32_t RADIO_FREQ_DEV_HZ   = 20000;      // 20 kHz FSK deviation
const uint32_t RADIO_RX_BW_HZ      = 162000;     // 162 kHz receiver filter
const int8_t   TX_POWER_DBM        = 10;         // 10 dBm
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble

// ----- Protocol settings -----
const uint8_t  NODE_ID      = 1;
const uint8_t  TYPE_DATA    = 1;
const uint8_t  TYPE_ACK     = 2;
const uint8_t  MAX_TRIES    = 5;
const uint16_t ACK_WAIT_MS  = 1500;
const uint16_t COOLDOWN_MS  = 3000;

// ----- Message: 6 bytes (same layout on both boards) -----
struct Message {
  uint8_t  nodeId;        // 1 byte : who sends
  uint8_t  messageType;   // 1 byte : TYPE_DATA or TYPE_ACK
  uint16_t counter;       // 2 bytes: message number
  uint16_t value;         // 2 bytes: data (seconds since start)
} __attribute__((packed));

// CSN, GDO0, RESET (not used), GDO2
CC1101 radio = new Module(PIN_CSN, PIN_GDO0, RADIOLIB_NC, PIN_GDO2);

ConfigFSK_t radioConfig;

Message  outMessage;
Message  inMessage;
uint16_t soundCounter = 0;
unsigned long lastSendTime = 0;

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

bool soundDetected() {
  int level = analogRead(PIN_SOUND_AO);
  return level > SOUND_THRESHOLD;
}

// Send one DATA packet. Returns true if the radio sent it.
bool sendData(uint16_t counterValue) {
  outMessage.nodeId      = NODE_ID;
  outMessage.messageType = TYPE_DATA;
  outMessage.counter     = counterValue;
  outMessage.value       = (uint16_t)(millis() / 1000);
  int16_t state = radio.transmit((uint8_t*)&outMessage, sizeof(outMessage));
  packetFlag = false;     // ignore the interrupt caused by our own transmission
  startListening();       // now listen for the ACK
  return state == RADIOLIB_ERR_NONE;
}

// Wait for an ACK with the same counter. Returns true if it arrives in time.
bool waitForAck(uint16_t counterValue) {
  unsigned long start = millis();
  while (millis() - start < ACK_WAIT_MS) {
    if (packetFlag) {
      packetFlag = false;
      int16_t state = radio.readData((uint8_t*)&inMessage, sizeof(inMessage));
      if (state == RADIOLIB_ERR_NONE &&
          inMessage.messageType == TYPE_ACK &&
          inMessage.counter == counterValue) {
        return true;
      }
      startListening();
    }
  }
  return false;
}

// Send until the ACK arrives, or give up after MAX_TRIES.
bool sendUntilAcked(uint16_t counterValue) {
  for (uint8_t attempt = 1; attempt <= MAX_TRIES; attempt++) {
    Serial.print("  try ");
    Serial.println(attempt);
    if (sendData(counterValue) && waitForAck(counterValue)) {
      return true;
    }
  }
  return false;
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
  Serial.println("Transmitter with sound sensor and ACK ready.");
}

void loop() {
  if (soundDetected() && millis() - lastSendTime >= COOLDOWN_MS) {
    soundCounter++;
    Serial.print("Sound #");
    Serial.println(soundCounter);
    bool confirmed = sendUntilAcked(soundCounter);
    lastSendTime = millis();
    if (confirmed) {
      Serial.println("  CONFIRMED: receiver took the message");
    } else {
      Serial.println("  NOT CONFIRMED after all tries");
    }
  }
}
