// Sensor-Box v3: Splintausloeser mit SG90
// Servo-Signal an GPIO 13, Servo-Plus an 5V (VIN/USB), GND gemeinsam.
// Befehle ueber Serial (oder spaeter per Funk): ZU, AUF, TEST
#include <ESP32Servo.h>
const int PIN_SERVO = 13;
const int WINKEL_ZU = 30;    // Splint in der Schlaufe
const int WINKEL_AUF = 90;   // +60 Grad: Schlaufe frei
Servo s;
void fahre(int w) { s.attach(PIN_SERVO, 500, 2400); s.write(w); delay(600); s.detach(); } // danach stromlos, kein Brummen
void setup() { Serial.begin(115200); fahre(WINKEL_ZU); Serial.println("Splint ZU. Befehle: ZU, AUF, TEST"); }
void loop() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim(); c.toUpperCase();
  if (c == "ZU") fahre(WINKEL_ZU);
  else if (c == "AUF") fahre(WINKEL_AUF);
  else if (c == "TEST") { fahre(WINKEL_AUF); delay(1000); fahre(WINKEL_ZU); }
  Serial.println("ok " + c);
}
