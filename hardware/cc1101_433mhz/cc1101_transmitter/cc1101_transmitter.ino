// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  TRANSMITTER  (board 1)
//  Sends one small 6-byte message every second.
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
const int8_t   TX_POWER_DBM        = 10;         // 10 dBm = max. Allowed: -30,-20,-15,-10,0,5,7,10
const uint16_t RADIO_PREAMBLE_BITS = 64;         // 8-byte preamble: receiver has time to lock (16, 24, 32, 48, 64, 96, 128, 192)

// ----- This board -----
const uint8_t  NODE_ID     = 1;
const uint8_t  TYPE_TEST   = 1;
const uint16_t SEND_PERIOD = 1000;          // ms between messages

// ----- Message: 6 bytes (all fields are multiples of 8 bits) -----
struct Message {
  uint8_t  nodeId;        // 1 byte : who sends
  uint8_t  messageType;   // 1 byte : what kind of message
  uint16_t counter;       // 2 bytes: message number
  uint16_t value;         // 2 bytes: data (here: seconds since start)
} __attribute__((packed));

// CSN, GDO0, RESET (not used), GDO2
CC1101 radio = new Module(PIN_CSN, PIN_GDO0, RADIOLIB_NC, PIN_GDO2);

ConfigFSK_t radioConfig;   // all radio settings, given to radio.begin()

Message  outMessage;
uint16_t sendCounter = 0;
uint16_t sentCount   = 0;
uint16_t errorCount  = 0;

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
// Step 1: start the radio
// ---------------------------------------------------------------
bool setupRadio() {
  fillRadioConfig();
  int16_t state = radio.begin(radioConfig);
  if (state != RADIOLIB_ERR_NONE) {
    Serial.print("Radio start failed, code ");
    Serial.println(state);
    return false;
  }
  return true;
}

// ---------------------------------------------------------------
// Step 2: fill the message
// ---------------------------------------------------------------
void buildMessage() {
  outMessage.nodeId      = NODE_ID;
  outMessage.messageType = TYPE_TEST;
  outMessage.counter     = sendCounter;
  outMessage.value       = (uint16_t)(millis() / 1000);
}

// ---------------------------------------------------------------
// Step 3: send it (no automatic ACK on the CC1101: "SENT" = it left the antenna)
// ---------------------------------------------------------------
int16_t sendMessage() {
  return radio.transmit((uint8_t*)&outMessage, sizeof(outMessage));
}

// ---------------------------------------------------------------
// Step 4: show the result on the Serial Monitor
// ---------------------------------------------------------------
void printResult(int16_t state) {
  Serial.print("Sent #");
  Serial.print(outMessage.counter);
  Serial.print("  value=");
  Serial.print(outMessage.value);
  Serial.print("  -> ");

  if (state == RADIOLIB_ERR_NONE) {
    sentCount++;
    Serial.print("SENT");
  } else {
    errorCount++;
    Serial.print("ERROR code ");
    Serial.print(state);
  }

  Serial.print("   sent=");
  Serial.print(sentCount);
  Serial.print(" errors=");
  Serial.println(errorCount);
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
  Serial.println("CC1101 transmitter ready.");
}

void loop() {
  buildMessage();
  int16_t state = sendMessage();
  printResult(state);
  sendCounter++;
  delay(SEND_PERIOD);
}
