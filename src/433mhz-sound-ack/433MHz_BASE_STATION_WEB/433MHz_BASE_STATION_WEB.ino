// ===============================================================
//  CC1101 (Ebyte E07-M1101D, 433 MHz)  -  BASE STATION with WEB PAGE (node 3)
//  Board: TTGO ESP32 (ESP32 Dev Module). The CC1101 is 3.3 V only.
//  What it does:
//    1. Listens for requests from the receiver (node 2).
//    2. Sends an ACK back, so the receiver stops retrying.
//    3. Prints each request on the Serial Monitor (115200 baud).
//    4. Joins your phone Wi-Fi (2.4 GHz) and shows a web page:
//       the last request and a table of the last 10 requests.
//  It does NOT create its own hotspot.
//  Open the page: read the IP on the Serial Monitor, then open http://<IP> in Chrome.
//  The PC must be on the same phone Wi-Fi.
//  A repeated request is ACKed again, but it is not counted twice.
//  Library: "RadioLib" by Jan Gromes, version 8.x
// ===============================================================

#include <RadioLib.h>
#include <WiFi.h>
#include <WebServer.h>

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

// ----- Memory: the last 10 requests, as HTML table rows (newest first) -----
const uint8_t MAX_HISTORY_ROWS = 10;
String  historyRows  = "";
uint8_t historyCount = 0;

// ----- Wi-Fi state -----
bool          wifiWasConnected = false;
unsigned long lastWifiTryTime  = 0;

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

// ----- Web page: refreshes every 2 seconds -----
void handleRoot() {
  String page = "<html><head><meta http-equiv='refresh' content='2'>";
  page += "<meta name='viewport' content='width=device-width, initial-scale=1'>";
  page += "<style>body{font-family:Arial;margin:16px}table{border-collapse:collapse}";
  page += "td,th{border:1px solid #999;padding:4px 8px;text-align:center}";
  page += ".big{font-size:22px;color:#b00020}</style></head><body>";
  page += "<h2>Base station (node 3)</h2>";
  page += "<p>Requests taken: <b>" + String(requestCount) + "</b>";
  page += " &nbsp; Running: " + formatTime(millis() / 1000) + "</p>";

  if (haveRequest) {
    page += "<p class='big'>ALARM from node " + String(lastFromNode);
    page += ", sound #" + String(lastCounter) + "</p>";
    page += "<p>Value: " + String(lastValue) + "<br>";
    page += "RSSI: " + String(lastRssiDbm, 1) + " dBm<br>";
    page += "LQI: " + String(lastLqi) + "</p>";
    page += "<h3>Last 10 requests</h3>";
    page += "<table><tr><th>Total</th><th>Sound #</th><th>From node</th><th>Value</th>";
    page += "<th>RSSI dBm</th><th>LQI</th><th>Time since start</th></tr>";
    page += historyRows;
    page += "</table>";
  } else {
    page += "<p>No request yet. Waiting for node 2...</p>";
  }
  page += "</body></html>";
  server.send(200, "text/html", page);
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

  if (!setupRadio()) {
    Serial.println("Check wiring and 3.3 V power.");
    while (true) {
      // stop here
    }
  }

  startWifi();
  waitForFirstWifi();
  server.on("/", handleRoot);
  server.begin();

  Serial.println("Base station ready. Listening for requests...");
}

void loop() {
  server.handleClient();
  keepWifiAlive();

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
