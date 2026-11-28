// Sensor-Box v2: Brenndraht-Ausloesung (ESP32, Arduino)
// MOSFET-Gate an GPIO 27 ueber 100 Ohm, 10 kOhm Pulldown Gate -> GND (Brenndraht bleibt beim Start sicher aus).
// Heizdraht: LiPo + -> Heizdraht -> MOSFET Drain, Source -> GND.

const int PIN_BRENN = 27;
const unsigned long BRENNZEIT_MS = 3000;   // 2-3 s reichen fuer Nylonleine; am Boden testen und anpassen

bool scharf = false;                        // erst nach "ARM" darf gebrannt werden

void brennen() {
  if (!scharf) return;
  digitalWrite(PIN_BRENN, HIGH);
  delay(BRENNZEIT_MS);
  digitalWrite(PIN_BRENN, LOW);             // immer wieder aus, auch wenn die Leine schon durch ist
  scharf = false;
}

void setup() {
  pinMode(PIN_BRENN, OUTPUT);
  digitalWrite(PIN_BRENN, LOW);
  Serial.begin(115200);
}

void loop() {
  // Test ueber USB-Seriell: "ARM" und dann "CUT" senden.
  // Im Flug denselben Ablauf ueber den CC1101 ausloesen (Befehl empfangen -> scharf = true / brennen()).
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n'); cmd.trim();
    if (cmd == "ARM") { scharf = true;  Serial.println("scharf"); }
    if (cmd == "CUT") { Serial.println("brenne"); brennen(); }
    if (cmd == "SAFE") { scharf = false; Serial.println("gesichert"); }
  }
}
