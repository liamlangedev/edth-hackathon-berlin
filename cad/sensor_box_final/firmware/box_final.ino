// Finale Sensor-Box: Splint-Ausloeser (SG90) + Kontroll-LED (KY-009)
// SG90: Signal GPIO 13, Plus 5V, GND. KY-009: R GPIO 25, G GPIO 26, B GPIO 27, "-" an GND (je 220-Ohm-Widerstand empfohlen).
// Befehle ueber Serial (spaeter per Funk): ZU, AUF, TEST
#include <ESP32Servo.h>
const int PIN_SERVO = 13, PIN_R = 25, PIN_G = 26, PIN_B = 27;
const int WINKEL_ZU = 30, WINKEL_AUF = 90;          // +60 Grad loest die Box vom Rig
Servo s;
void led(bool r, bool g, bool b) { digitalWrite(PIN_R, r); digitalWrite(PIN_G, g); digitalWrite(PIN_B, b); }
void fahre(int w) { s.attach(PIN_SERVO, 500, 2400); s.write(w); delay(600); s.detach(); }
void setup() {
  pinMode(PIN_R, OUTPUT); pinMode(PIN_G, OUTPUT); pinMode(PIN_B, OUTPUT);
  Serial.begin(115200); fahre(WINKEL_ZU); led(0, 0, 1);  // blau = bereit, haengt am Rig
}
void loop() {
  static uint32_t t = 0;
  if (millis() - t > 2000) { t = millis(); digitalWrite(PIN_G, HIGH); delay(40); digitalWrite(PIN_G, LOW); }  // gruenes Lebenszeichen
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim(); c.toUpperCase();
  if (c == "ZU") { fahre(WINKEL_ZU); led(0, 0, 1); }
  else if (c == "AUF") { led(1, 0, 0); fahre(WINKEL_AUF); led(0, 0, 0); }   // rot = Ausloesen
  else if (c == "TEST") { fahre(WINKEL_AUF); delay(1000); fahre(WINKEL_ZU); }
  Serial.println("ok " + c);
}
