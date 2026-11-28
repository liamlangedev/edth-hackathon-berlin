// ===============================================================
//  nRF24L01+ PA+LNA  -  RECEIVER  (Arduino Nano, board 2)
//  Waits for messages and prints them. The ACK is sent automatically.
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
const uint8_t  READ_PIPE     = 1;               // use pipe 1 (avoid pipe 0 for receiving)

// ----- Message: 6 bytes (same layout as the transmitter) -----
struct Message {
  uint8_t  nodeId;
  uint8_t  messageType;
  uint16_t counter;
  uint16_t value;
} __attribute__((packed));

RF24 radio(PIN_CE, PIN_CSN);

Message  inMessage;
uint16_t receivedCount = 0;
uint16_t lastCounter   = 0;
uint16_t lostCount     = 0;
bool     firstMessage  = true;

// ---------------------------------------------------------------
// Step 1: start the radio with the same settings as the transmitter
// ---------------------------------------------------------------
bool setupRadio() {
  if (!radio.begin()) {
    return false;
  }
  radio.setPALevel(RF24_PA_LOW);
  radio.setDataRate(RF24_250KBPS);
  radio.setChannel(RADIO_CHANNEL);
  radio.openReadingPipe(READ_PIPE, PIPE_ADDRESS);  // may show a "deprecated" warning: it still works
  radio.startListening();                          // receiver mode
  return true;
}

// ---------------------------------------------------------------
// Step 2: is there a new message?
// ---------------------------------------------------------------
bool messageWaiting() {
  return radio.available();
}

// ---------------------------------------------------------------
// Step 3: read it
// ---------------------------------------------------------------
void readMessage() {
  radio.read(&inMessage, sizeof(inMessage));
  receivedCount++;
}

// ---------------------------------------------------------------
// Step 4: count lost messages (gap in the counter numbers)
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
// Step 5: show it on the Serial Monitor
// ---------------------------------------------------------------
void printMessage() {
  Serial.print("Got from node ");
  Serial.print(inMessage.nodeId);
  Serial.print("  type=");
  Serial.print(inMessage.messageType);
  Serial.print("  #");
  Serial.print(inMessage.counter);
  Serial.print("  value=");
  Serial.print(inMessage.value);
  Serial.print("   received=");
  Serial.print(receivedCount);
  Serial.print(" lost=");
  Serial.println(lostCount);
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
  Serial.println("Receiver ready. Waiting...");
}

void loop() {
  if (messageWaiting()) {
    readMessage();
    checkLostMessages();
    printMessage();
  }
}
