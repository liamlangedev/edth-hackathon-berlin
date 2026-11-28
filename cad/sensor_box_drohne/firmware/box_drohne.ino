// Sensor-Box (Drohnen-Version): kein Servo mehr in der Box.
// KY-009 Kontroll-LED: R GPIO 25, G GPIO 26, B GPIO 27, "-" an GND (je 220 Ohm empfohlen).
// Gruener Blitz alle 2 s = laeuft. Funk/Sensor-Code (CC1101, KY-038) kommt aus eurem Mesh-Sketch dazu.
const int PIN_R = 25, PIN_G = 26, PIN_B = 27;
void led(bool r, bool g, bool b) { digitalWrite(PIN_R, r); digitalWrite(PIN_G, g); digitalWrite(PIN_B, b); }
void setup() { pinMode(PIN_R, OUTPUT); pinMode(PIN_G, OUTPUT); pinMode(PIN_B, OUTPUT); led(0, 0, 1); delay(1500); led(0, 0, 0); }
void loop() { digitalWrite(PIN_G, HIGH); delay(40); digitalWrite(PIN_G, LOW); delay(1960); }
