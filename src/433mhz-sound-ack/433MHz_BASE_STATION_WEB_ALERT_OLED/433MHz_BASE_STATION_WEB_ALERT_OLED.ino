// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  BASE STATION with WEB PAGE, ALERT and OLED SCREEN (node 3)
//  Board: TTGO ESP32 (ESP32 Dev Module). The CC1101 is 3.3 V only.
//  What it does:
//    1. Listens for requests from the receiver (node 2).
//    2. Sends an ACK back, so the receiver stops retrying.
//    3. Prints each request on the Serial Monitor (115200 baud).
//    4. Joins your phone Wi-Fi (2.4 GHz) and shows a web page:
//       the last request and a table of the last 10 requests.
//    5. NEW: the page updates by itself every second (no page reload).
//       When a new sound request arrives, a big red "SOUND HEARD" banner
//       flashes for 6 seconds and the browser plays a beep.
//       Click "Turn sound alert ON" once on the page (browsers need one click).
//    6. NEW: shows messages on the small OLED screen of the TTGO board:
//       WAITING..., SOUND! (when a sound request arrives), the IP address.
//       The program searches the screen by itself (pins + address) at start
//       and prints "OLED found: SDA=.. SCL=.." on the Serial Monitor.
//  It does NOT create its own hotspot.
//  Open the page: read the IP on the Serial Monitor, then open http://<IP> in Chrome.
//  The PC must be on the same phone Wi-Fi.
//  A repeated request is ACKed again, but it is not counted twice.
//  Library: "RadioLib" by Jan Gromes, version 8.x
// ===============================================================

#include <RadioLib.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>

// ----- Wi-Fi (your phone hotspot, 2.4 GHz) -----
const char* HOME_SSID     = "YOUR_WIFI_NAME";      // put your Wi-Fi name here
const char* HOME_PASSWORD = "YOUR_WIFI_PASSWORD";  // put your Wi-Fi password here
const uint16_t WIFI_FIRST_WAIT_MS = 15000;   // wait this long at start
const uint16_t WIFI_RETRY_MS      = 10000;   // then retry every 10 seconds

WebServer server(80);

// ----- Pins (this TTGO board: the OLED uses GPIO 4, 15 and 16, so we avoid them) -----
const uint8_t PIN_CSN  = 5;    // module pin 4
const uint8_t PIN_GDO0 = 17;   // module pin 3
const uint8_t PIN_GDO2 = 21;   // module pin 8

// ----- OLED screen (built into the TTGO board: SSD1306, 128 x 64 pixels, I2C) -----
uint8_t        oledSda       = 4;      // these 3 are found by findOled() at start
uint8_t        oledScl       = 15;
uint8_t        oledAddress   = 0x3C;
const uint8_t  OLED_RST      = 16;     // reset pin of most TTGO screens
const uint16_t SOUND_SHOW_MS = 5000;   // "SOUND!" stays on the screen this long
const uint16_t DOTS_STEP_MS  = 1000;   // the dots after WAITING move every second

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
unsigned long lastRequestMillis = 0;   // when the last request arrived

// ----- Memory: the last 10 requests, as HTML table rows (newest first) -----
const uint8_t MAX_HISTORY_ROWS = 10;
String  historyRows  = "";
uint8_t historyCount = 0;

// ----- Wi-Fi state -----
bool          wifiWasConnected = false;
unsigned long lastWifiTryTime  = 0;

// ----- Screen state -----
// The only two arrays in this program: the picture memory and the letter shapes.
bool          oledPresent   = false;
uint8_t       screenBuffer[1024];     // 128 columns x 8 pages (one byte = 8 pixels)
bool          showingSound  = false;
unsigned long soundShownAt  = 0;
unsigned long lastDotsTime  = 0;
uint8_t       dotsCount     = 0;

// Letter shapes 5 x 7 pixels, for the characters from ' ' (32) to 'Z' (90).
// Each letter = 5 columns, the lowest bit of a byte is the top pixel.
const uint8_t FONT_5X7[][5] PROGMEM = {
  {0x00,0x00,0x00,0x00,0x00}, {0x00,0x00,0x5F,0x00,0x00}, {0x00,0x07,0x00,0x07,0x00}, {0x14,0x7F,0x14,0x7F,0x14},
  {0x24,0x2A,0x7F,0x2A,0x12}, {0x23,0x13,0x08,0x64,0x62}, {0x36,0x49,0x56,0x20,0x50}, {0x00,0x08,0x07,0x03,0x00},
  {0x00,0x1C,0x22,0x41,0x00}, {0x00,0x41,0x22,0x1C,0x00}, {0x2A,0x1C,0x7F,0x1C,0x2A}, {0x08,0x08,0x3E,0x08,0x08},
  {0x00,0x80,0x70,0x30,0x00}, {0x08,0x08,0x08,0x08,0x08}, {0x00,0x00,0x60,0x60,0x00}, {0x20,0x10,0x08,0x04,0x02},
  {0x3E,0x51,0x49,0x45,0x3E}, {0x00,0x42,0x7F,0x40,0x00}, {0x72,0x49,0x49,0x49,0x46}, {0x21,0x41,0x49,0x4D,0x33},
  {0x18,0x14,0x12,0x7F,0x10}, {0x27,0x45,0x45,0x45,0x39}, {0x3C,0x4A,0x49,0x49,0x31}, {0x41,0x21,0x11,0x09,0x07},
  {0x36,0x49,0x49,0x49,0x36}, {0x46,0x49,0x49,0x29,0x1E}, {0x00,0x00,0x14,0x00,0x00}, {0x00,0x40,0x34,0x00,0x00},
  {0x00,0x08,0x14,0x22,0x41}, {0x14,0x14,0x14,0x14,0x14}, {0x00,0x41,0x22,0x14,0x08}, {0x02,0x01,0x59,0x09,0x06},
  {0x3E,0x41,0x5D,0x59,0x4E}, {0x7C,0x12,0x11,0x12,0x7C}, {0x7F,0x49,0x49,0x49,0x36}, {0x3E,0x41,0x41,0x41,0x22},
  {0x7F,0x41,0x41,0x41,0x3E}, {0x7F,0x49,0x49,0x49,0x41}, {0x7F,0x09,0x09,0x09,0x01}, {0x3E,0x41,0x41,0x51,0x73},
  {0x7F,0x08,0x08,0x08,0x7F}, {0x00,0x41,0x7F,0x41,0x00}, {0x20,0x40,0x41,0x3F,0x01}, {0x7F,0x08,0x14,0x22,0x41},
  {0x7F,0x40,0x40,0x40,0x40}, {0x7F,0x02,0x1C,0x02,0x7F}, {0x7F,0x04,0x08,0x10,0x7F}, {0x3E,0x41,0x41,0x41,0x3E},
  {0x7F,0x09,0x09,0x09,0x06}, {0x3E,0x41,0x51,0x21,0x5E}, {0x7F,0x09,0x19,0x29,0x46}, {0x26,0x49,0x49,0x49,0x32},
  {0x03,0x01,0x7F,0x01,0x03}, {0x3F,0x40,0x40,0x40,0x3F}, {0x1F,0x20,0x40,0x20,0x1F}, {0x3F,0x40,0x38,0x40,0x3F},
  {0x63,0x14,0x08,0x14,0x63}, {0x03,0x04,0x78,0x04,0x03}, {0x61,0x59,0x49,0x4D,0x43}
};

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

// ---------------------------------------------------------------
// OLED screen: small drawing functions (no extra library needed)
// ---------------------------------------------------------------
void oledSendCommand(uint8_t command) {
  Wire.beginTransmission(oledAddress);
  Wire.write(0x00);                   // 0x00 = the next bytes are commands
  Wire.write(command);
  Wire.endTransmission();
}

void oledSendCommandWithValue(uint8_t command, uint8_t value) {
  Wire.beginTransmission(oledAddress);
  Wire.write(0x00);
  Wire.write(command);
  Wire.write(value);
  Wire.endTransmission();
}

// Pins the screen could be connected to (function instead of an array)
const uint8_t CANDIDATE_PIN_COUNT = 15;
uint8_t candidatePin(uint8_t index) {
  switch (index) {
    case 0:  return 4;
    case 1:  return 5;
    case 2:  return 12;
    case 3:  return 13;
    case 4:  return 14;
    case 5:  return 15;
    case 6:  return 16;
    case 7:  return 17;
    case 8:  return 21;
    case 9:  return 22;
    case 10: return 25;
    case 11: return 26;
    case 12: return 27;
    case 13: return 32;
    default: return 33;
  }
}

bool screenAnswersAt(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission() == 0;
}

// Try every pair of pins as SDA / SCL and the two usual addresses
bool findOled() {
  for (uint8_t sdaIndex = 0; sdaIndex < CANDIDATE_PIN_COUNT; sdaIndex++) {
    for (uint8_t sclIndex = 0; sclIndex < CANDIDATE_PIN_COUNT; sclIndex++) {
      if (sdaIndex == sclIndex) {
        continue;
      }
      uint8_t sdaPin = candidatePin(sdaIndex);
      uint8_t sclPin = candidatePin(sclIndex);
      Wire.begin(sdaPin, sclPin);

      uint8_t foundAddress = 0;
      if (screenAnswersAt(0x3C)) {
        foundAddress = 0x3C;
      } else if (screenAnswersAt(0x3D)) {
        foundAddress = 0x3D;
      }

      if (foundAddress != 0) {
        oledSda     = sdaPin;
        oledScl     = sclPin;
        oledAddress = foundAddress;
        return true;
      }
      Wire.end();
    }
  }
  return false;
}

// Start the screen. Returns false if no screen answers.
bool setupOled() {
  pinMode(OLED_RST, OUTPUT);          // short reset pulse
  digitalWrite(OLED_RST, LOW);
  delay(20);
  digitalWrite(OLED_RST, HIGH);
  delay(20);

  if (!findOled()) {
    return false;
  }
  Serial.print("OLED found: SDA=");
  Serial.print(oledSda);
  Serial.print(" SCL=");
  Serial.print(oledScl);
  Serial.print(" address=0x");
  Serial.println(oledAddress, HEX);
  Wire.setClock(400000);

  oledSendCommand(0xAE);                       // display off
  oledSendCommandWithValue(0xD5, 0x80);        // clock
  oledSendCommandWithValue(0xA8, 0x3F);        // 64 lines
  oledSendCommandWithValue(0xD3, 0x00);        // no offset
  oledSendCommand(0x40);                       // start line 0
  oledSendCommandWithValue(0x8D, 0x14);        // charge pump on
  oledSendCommandWithValue(0x20, 0x00);        // horizontal addressing
  oledSendCommand(0xA1);                       // flip left-right
  oledSendCommand(0xC8);                       // flip up-down
  oledSendCommandWithValue(0xDA, 0x12);        // pin layout
  oledSendCommandWithValue(0x81, 0xCF);        // contrast
  oledSendCommandWithValue(0xD9, 0xF1);
  oledSendCommandWithValue(0xDB, 0x40);
  oledSendCommand(0xA4);                       // show the memory
  oledSendCommand(0xA6);                       // normal colors
  oledSendCommand(0xAF);                       // display on
  return true;
}

void oledClear() {
  for (uint16_t i = 0; i < 1024; i++) {
    screenBuffer[i] = 0;
  }
}

// Send the whole picture memory to the screen
// GPIO 5 is used twice on this board: as the OLED data line (SDA) and as the
// CC1101 chip select (CSN). After the radio starts, the radio owns pin 5.
// So before each screen update we give pin 5 back to the I2C bus,
// and afterwards we give it back to the radio (CSN = high = not selected).
void oledBusOn() {
  Wire.end();
  Wire.begin(oledSda, oledScl);
  Wire.setClock(400000);
}

void oledBusOff() {
  Wire.end();
  pinMode(PIN_CSN, OUTPUT);
  digitalWrite(PIN_CSN, HIGH);
}

void oledShow() {
  oledBusOn();
  Wire.beginTransmission(oledAddress);        // columns 0..127
  Wire.write(0x00);
  Wire.write(0x21);
  Wire.write(0);
  Wire.write(127);
  Wire.endTransmission();

  Wire.beginTransmission(oledAddress);        // pages 0..7
  Wire.write(0x00);
  Wire.write(0x22);
  Wire.write(0);
  Wire.write(7);
  Wire.endTransmission();

  for (uint16_t start = 0; start < 1024; start += 16) {
    Wire.beginTransmission(oledAddress);
    Wire.write(0x40);                          // 0x40 = the next bytes are pixels
    for (uint8_t i = 0; i < 16; i++) {
      Wire.write(screenBuffer[start + i]);
    }
    Wire.endTransmission();
  }
  oledBusOff();
}

// Put 8 vertical pixels at column x of one page (a page = a row of 8 pixels)
void putColumn(uint8_t x, uint8_t page, uint8_t pixels) {
  if (x < 128 && page < 8) {
    screenBuffer[page * 128 + x] |= pixels;
  }
}

// Draw one letter. scale 1 = small (1 page high), scale 2 = big (2 pages high)
void drawLetter(uint8_t x, uint8_t page, char letter, uint8_t scale) {
  if (letter >= 'a' && letter <= 'z') {
    letter = letter - 32;                      // small letters -> capital letters
  }
  if (letter < 32 || letter > 90) {
    letter = '?';
  }

  for (uint8_t column = 0; column < 5; column++) {
    uint8_t pixels = pgm_read_byte(&FONT_5X7[letter - 32][column]);

    if (scale == 1) {
      putColumn(x + column, page, pixels);
    } else {
      uint16_t doubled = 0;                    // every pixel becomes 2 pixels high
      for (uint8_t bitNumber = 0; bitNumber < 8; bitNumber++) {
        if (pixels & (1 << bitNumber)) {
          doubled |= (3 << (bitNumber * 2));
        }
      }
      for (uint8_t copy = 0; copy < 2; copy++) {   // and 2 pixels wide
        putColumn(x + column * 2 + copy, page,     doubled & 0xFF);
        putColumn(x + column * 2 + copy, page + 1, doubled >> 8);
      }
    }
  }
}

void drawText(uint8_t x, uint8_t page, String text, uint8_t scale) {
  uint8_t letterWidth = 6 * scale;             // 5 pixels + 1 empty column
  for (uint8_t i = 0; i < text.length(); i++) {
    drawLetter(x + i * letterWidth, page, text[i], scale);
  }
}

// ---------------------------------------------------------------
// Screen messages (what you see on the TTGO)
// ---------------------------------------------------------------
String wifiLine() {
  if (WiFi.status() == WL_CONNECTED) {
    return WiFi.localIP().toString();
  }
  return "NO WIFI";
}

// Layout: top line = title, big text in the middle, two small lines, Wi-Fi line
void showScreen(String bigText, String line1, String line2) {
  if (!oledPresent) {
    return;
  }
  oledClear();
  drawText(0, 0, "BASE STATION", 1);
  drawText(84, 0, "N:" + String(requestCount), 1);
  drawText(0, 2, bigText, 2);
  drawText(0, 5, line1, 1);
  drawText(0, 6, line2, 1);
  drawText(0, 7, wifiLine(), 1);
  oledShow();
}

void showStarting(String detail) {
  showScreen("STARTING", detail, "");
}

void showWaiting() {
  String bigText = "WAITING";
  for (uint8_t i = 0; i < dotsCount; i++) {
    bigText += ".";
  }
  String line1 = "NO SOUND YET";
  if (haveRequest) {
    line1 = "LAST: NODE " + String(lastFromNode) + " #" + String(lastCounter);
  }
  showScreen(bigText, line1, "LISTENING 434.4 MHZ");
}

// Shown when a new sound request arrived and the ACK was sent
void showSound() {
  showingSound = true;
  soundShownAt = millis();
  showScreen("SOUND!",
             "FROM NODE " + String(lastFromNode) + " #" + String(lastCounter),
             "ACK SENT " + String(lastRssiDbm, 0) + " DBM");
}

// Called in loop: go back to WAITING after a few seconds, move the dots
void updateScreen() {
  if (showingSound && millis() - soundShownAt >= SOUND_SHOW_MS) {
    showingSound = false;
    showWaiting();
  }
  if (!showingSound && millis() - lastDotsTime >= DOTS_STEP_MS) {
    lastDotsTime = millis();
    dotsCount = (dotsCount + 1) % 4;
    showWaiting();
  }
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

// "3 min 12 s" from a number of seconds
String formatTime(unsigned long totalSeconds) {
  unsigned long minutes = totalSeconds / 60;
  unsigned long seconds = totalSeconds % 60;
  return String(minutes) + " min " + String(seconds) + " s";
}

// Add the new request at the top of the table, keep only the last 10
void addHistoryRow() {
  String row = "<tr>";
  row += "<td>" + String(requestCount) + "</td>";
  row += "<td>" + String(lastCounter) + "</td>";
  row += "<td>" + String(lastFromNode) + "</td>";
  row += "<td>" + String(lastValue) + "</td>";
  row += "<td>" + String(lastRssiDbm, 1) + "</td>";
  row += "<td>" + String(lastLqi) + "</td>";
  row += "<td>" + formatTime(millis() / 1000) + "</td>";
  row += "</tr>";

  historyRows = row + historyRows;

  if (historyCount < MAX_HISTORY_ROWS) {
    historyCount++;
  } else {
    int lastRowStart = historyRows.lastIndexOf("<tr>");
    historyRows = historyRows.substring(0, lastRowStart);
  }
}

// Keep the request in memory (the "server" record)
void saveRequest(float rssiDbm, uint8_t lqi) {
  haveRequest  = true;
  lastFromNode = inMessage.nodeId;
  lastCounter  = inMessage.counter;
  lastValue    = inMessage.value;
  lastRssiDbm  = rssiDbm;
  lastLqi      = lqi;
  requestCount++;
  lastRequestMillis = millis();
  addHistoryRow();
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

// ----- Web page: loaded once, then it asks /data every second -----
const char PAGE_HTML[] PROGMEM = R"rawliteral(
<html><head>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<style>
body{font-family:Arial;margin:16px}
table{border-collapse:collapse}
td,th{border:1px solid #999;padding:4px 8px;text-align:center}
#banner{font-size:34px;font-weight:bold;text-align:center;padding:24px;border-radius:8px;margin:12px 0;
        background:#e8f5e9;color:#2e7d32}
#banner.alarm{background:#d50000;color:#fff;animation:blink 0.5s infinite}
@keyframes blink{50%{opacity:0.35}}
button{font-size:18px;padding:8px 14px}
</style></head><body>
<h2>Base station (node 3)</h2>
<p><button id='soundButton' onclick='toggleSound()'>Turn sound alert ON</button></p>
<div id='banner'>WAITING...</div>
<p id='info'>Connecting...</p>
<div id='details'></div>
<script>
var soundOn = false;
var lastCount = -1;
var audioContext = null;

function toggleSound() {
  soundOn = !soundOn;
  if (soundOn && audioContext == null) {
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
  }
  document.getElementById('soundButton').innerText = soundOn ? 'Sound alert is ON (click to turn off)' : 'Turn sound alert ON';
  if (soundOn) { beep(); }
}

function beep() {
  if (!soundOn || audioContext == null) { return; }
  var oscillator = audioContext.createOscillator();
  oscillator.type = 'square';
  oscillator.frequency.value = 880;
  oscillator.connect(audioContext.destination);
  oscillator.start();
  oscillator.stop(audioContext.currentTime + 0.4);
}

function showData(text) {
  // text = count|node|counter|value|rssi|lqi|ageSeconds|runningSeconds|rows
  var part = text.split('|');
  var count = parseInt(part[0]);
  var age = parseInt(part[6]);
  var banner = document.getElementById('banner');

  if (count > 0 && age < 6) {
    banner.className = 'alarm';
    banner.innerText = 'SOUND HEARD! node ' + part[1] + ', sound #' + part[2];
    document.title = 'SOUND HEARD!';
  } else {
    banner.className = '';
    banner.innerText = 'WAITING...';
    document.title = 'Base station';
  }
  if (lastCount >= 0 && count > lastCount) { beep(); }
  lastCount = count;

  document.getElementById('info').innerText = 'Requests taken: ' + count + '   Running: ' + part[7] + ' s';
  var details = '';
  if (count > 0) {
    details = '<p>Value: ' + part[3] + '<br>RSSI: ' + part[4] + ' dBm<br>LQI: ' + part[5] + '</p>';
    details += '<h3>Last 10 requests</h3><table><tr><th>Total</th><th>Sound #</th><th>From node</th><th>Value</th>';
    details += '<th>RSSI dBm</th><th>LQI</th><th>Time since start</th></tr>' + part[8] + '</table>';
  } else {
    details = '<p>No request yet. Waiting for node 2...</p>';
  }
  document.getElementById('details').innerHTML = details;
}

function askData() {
  fetch('/data').then(function(answer) { return answer.text(); })
    .then(showData)
    .catch(function() { document.getElementById('info').innerText = 'No answer from the base station...'; });
}
askData();
setInterval(askData, 1000);
</script>
</body></html>
)rawliteral";

void handleRoot() {
  server.send_P(200, "text/html", PAGE_HTML);
}

// Short answer for the page: fields separated by |
void handleData() {
  unsigned long ageSeconds = 999999;
  if (haveRequest) {
    ageSeconds = (millis() - lastRequestMillis) / 1000;
  }
  String answer = String(requestCount) + "|" + String(lastFromNode) + "|" + String(lastCounter) + "|";
  answer += String(lastValue) + "|" + String(lastRssiDbm, 1) + "|" + String(lastLqi) + "|";
  answer += String(ageSeconds) + "|" + String(millis() / 1000) + "|" + historyRows;
  server.send(200, "text/plain", answer);
}

// ---------------------------------------------------------------
// Wi-Fi: join the phone hotspot (station only, no hotspot of our own)
// ---------------------------------------------------------------
void startWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(HOME_SSID, HOME_PASSWORD);
  lastWifiTryTime = millis();
}

void printWifiAddress() {
  Serial.print("Wi-Fi connected. Open this in Chrome: http://");
  Serial.println(WiFi.localIP());
}

void waitForFirstWifi() {
  unsigned long startWait = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startWait < WIFI_FIRST_WAIT_MS) {
    delay(300);
  }
  if (WiFi.status() == WL_CONNECTED) {
    wifiWasConnected = true;
    printWifiAddress();
  } else {
    Serial.println("Phone Wi-Fi not found yet. Radio works. Will keep trying.");
  }
}

// Called in loop: print the address when it connects, retry when it is lost
void keepWifiAlive() {
  bool connected = (WiFi.status() == WL_CONNECTED);

  if (connected && !wifiWasConnected) {
    wifiWasConnected = true;
    printWifiAddress();
  }
  if (!connected) {
    wifiWasConnected = false;
    if (millis() - lastWifiTryTime >= WIFI_RETRY_MS) {
      lastWifiTryTime = millis();
      WiFi.disconnect();
      WiFi.begin(HOME_SSID, HOME_PASSWORD);
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);                    // wait for the capacitor to charge

  oledPresent = setupOled();
  if (oledPresent) {
    Serial.println("OLED screen ready.");
  } else {
    Serial.println("OLED screen not found (the rest works without it).");
  }
  showStarting("RADIO...");

  if (!setupRadio()) {
    Serial.println("Check wiring and 3.3 V power.");
    showScreen("RADIO ERR", "CHECK WIRING", "AND 3.3 V POWER");
    while (true) {
      // stop here
    }
  }

  showStarting("WI-FI...");
  startWifi();
  waitForFirstWifi();
  server.on("/", handleRoot);
  server.on("/data", handleData);
  server.begin();

  Serial.println("Base station ready. Listening for requests...");
  showWaiting();
}

void loop() {
  server.handleClient();
  keepWifiAlive();
  updateScreen();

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
      showSound();             // after the ACK, so the ACK is not delayed
    }
  } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
    Serial.println("Packet damaged (CRC error), no ACK sent");
  }

  startListening();
}
