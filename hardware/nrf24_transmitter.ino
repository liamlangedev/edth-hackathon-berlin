// ===============================================================
//  nRF24L01+ PA+LNA  -  TRANSMITTER  (Arduino Nano, board 1)
//  Sends one small message every second and checks the ACK.
//  Library: "RF24" by TMRh20 (install from Library Manager)
// ===============================================================

#include <SPI.h>
#include <RF24.h>

// ----- Pins (Nano) -----
const uint8_t PIN_CE  = 9;
const uint8_t PIN_CSN = 10;

// ----- Radio settings (must be the SAME on both boards) -----
const uint8_t  RADIO_CHANNEL = 76;              // 2476 MHz, inside the EU 2.4 GHz band (use 0..83)
const uint64_t PIPE_ADDRESS  = 0xE8E8F0F0E1LL;  // 5-byte address, same on both boards

// ----- This board -----
const uint8_t NODE_ID      = 1;
const uint8_t TYPE_TEST    = 1;
const uint16_t SEND_PERIOD = 1000;              // ms between messages

// ----- Message: 6 bytes (all fields are multiples of 8 bits) -----
struct Message {
  uint8_t  nodeId;        // 1 byte : who sends
  uint8_t  messageType;   // 1 byte : what kind of message
  uint16_t counter;       // 2 bytes: message number
  uint16_t value;         // 2 bytes: data (here: seconds since start)
} __attribute__((packed));

RF24 radio(PIN_CE, PIN_CSN);

Message  outMessage;
uint16_t sendCounter    = 0;
uint16_t deliveredCount = 0;
uint16_t failedCount    = 0;

// ---------------------------------------------------------------
// Step 1: start the radio with safe settings
// ---------------------------------------------------------------
bool setupRadio() {
  if (!radio.begin()) {
    return false;                       // module not found
  }
  radio.setPALevel(RF24_PA_LOW);        // LOW for table tests (PA+LNA modules close together)
  radio.setDataRate(RF24_250KBPS);      // slowest = longest range
  radio.setChannel(RADIO_CHANNEL);
  radio.setRetries(5, 15);              // wait 1.5 ms between tries, up to 15 tries
  radio.openWritingPipe(PIPE_ADDRESS);  // may show a "deprecated" warning: it still works
  radio.stopListening();                // transmitter mode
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
// Step 3: send it (true = the receiver sent back an ACK)
// ---------------------------------------------------------------
bool sendMessage() {
  return radio.write(&outMessage, sizeof(outMessage));
}

// ---------------------------------------------------------------
// Step 4: show the result on the Serial Monitor
// ---------------------------------------------------------------
void printResult(bool delivered) {
  if (delivered) {
    deliveredCount++;
  } else {
    failedCount++;
  }

  Serial.print("Sent #");
  Serial.print(outMessage.counter);
  Serial.print("  value=");
  Serial.print(outMessage.value);
  Serial.print("  -> ");
  Serial.print(delivered ? "DELIVERED (ACK)" : "FAILED (no ACK)");
  Serial.print("   ok=");
  Serial.print(deliveredCount);
  Serial.print(" fail=");
  Serial.println(failedCount);
}

void setup() {
  Serial.begin(9600);
  delay(1000);                          // wait for the big capacitor (4700 uF) to charge

  if (!setupRadio()) {
    Serial.println("Radio NOT found. Check wiring, 3.3V power and the capacitor.");
    while (true) {
      // stop here
    }
  }
  Serial.println("Transmitter ready.");
}

void loop() {
  buildMessage();
  bool delivered = sendMessage();
  printResult(delivered);
  sendCounter++;
  delay(SEND_PERIOD);
}
