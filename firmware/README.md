# Firmware (ESPectre)

Uses the official **ESPectre** (`3.2.2`) Arduino library on ESP32.

1. Open `firmware.ino` and set `WIFI_SSID` and `WIFI_PASS` to your **2.4 GHz** Wi-Fi or phone hotspot.
2. Compile and upload with Arduino IDE (**ESP32 Dev Module**) or Arduino CLI:
   ```powershell
   arduino-cli lib install ESPectre
   arduino-cli compile --fqbn esp32:esp32:esp32 firmware
   arduino-cli upload --fqbn esp32:esp32:esp32 --port COM8 firmware
   ```
3. Serial output runs at **115200 baud**:
   `ESPECTRE,<ready>,<calibrating>,<motion>,<movement>,<threshold>,<rssi>,<channel>`
