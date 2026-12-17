#include <WiFi.h>
#include <ESPectre.h>

const char *WIFI_SSID = "Devang";
const char *WIFI_PASS = "Devang@123";

ESPectre sensor;
unsigned long lastPrint = 0;

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  sensor.begin();
  sensor.runtime().set_traffic_generator_mode(espectre::TrafficGeneratorMode::WIFI_RAW);
}

void loop() {
  sensor.loop();

  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "RECALIBRATE") {
      sensor.runtime().trigger_recalibration();
    } else if (cmd.startsWith("THRESHOLD:")) {
      float t = cmd.substring(10).toFloat();
      sensor.runtime().set_threshold(t);
    }
  }

  unsigned long now = millis();
  if (now - lastPrint >= 100) {
    lastPrint = now;
    auto snap = sensor.runtime().snapshot();
    int ready = sensor.ready() ? 1 : 0;
    int cal = snap.calibrating ? 1 : 0;
    int motion = sensor.motion() ? 1 : 0;
    Serial.printf("ESPECTRE,%d,%d,%d,%.4f,%.4f,%d,%u\n",
                  ready,
                  cal,
                  motion,
                  sensor.movement(),
                  sensor.threshold(),
                  (int)snap.link_rssi_dbm,
                  (unsigned)snap.link_channel);
  }

  delay(2);
}
