<div align="center">

# AirSense

**Device-Free Human Body Movement Sensing via ESP32 Wi-Fi Channel State Information (CSI)**

</div>

## Overview

**AirSense** is a passive (device-free) indoor human movement sensing system built on low-cost **ESP32** hardware. By analyzing variations in **2.4 GHz Wi-Fi Channel State Information (CSI)** rather than cameras, microphones, or body-worn sensors, AirSense detects human body movement in a calibrated indoor space and streams real-time telemetry to a web monitoring interface.

### Key Capabilities
- **On-Device CSI Processing:** Runs the [ESPectre](https://github.com/francescopace/espectre) (`3.2.2`) sensing engine directly on an ESP32 over an existing 2.4 GHz Wi-Fi access point or mobile hotspot.
- **Automated Room Calibration:** Learns the quiet-room baseline on startup and supports on-demand recalibration from the web interface.
- **Real-Time Telemetry Stream:** Streams normalized movement scores (`0.0`–`1.0`), detection states (`STILL` / `MOTION`), RSSI, and channel data over USB serial to a Python FastAPI server and WebSocket clients.
- **Interactive Monitoring UI:** Visualizes movement dynamics against the active detection threshold on a live time-series line graph with real-time threshold tuning.

---

## Sensing Principle

Indoor 2.4 GHz Wi-Fi signals travel from transmitter to receiver across both a direct Line-of-Sight (LOS) path and multiple reflected paths off walls, furniture, and occupants (**multipath propagation**). Because the human body is conductive and water-rich, bodily motion alters reflection path lengths, scattering, and LOS shadowing.

CSI exposes per-subcarrier complex channel estimates across OFDM subcarriers, capturing fine-grained multipath changes that coarse packet-level power measurements miss:

| Metric | Measurement Granularity | Multipath Preservation | Motion Sensitivity |
|---|---|---|---|
| **RSSI** | Single scalar power value (dBm) per packet | Collapsed into one aggregate value | Coarse; prone to multipath fading blind spots |
| **CSI** | Complex value per OFDM subcarrier per packet | Preserves frequency-selective subcarrier structure | High; captures subtle body and limb perturbations |

---

## System Architecture

```text
+-----------------------------------+
|  2.4 GHz Wi-Fi AP / Hotspot (TX)  |
+-----------------+-----------------+
                  |  2.4 GHz OFDM frames modulated by human motion
                  v
+-----------------------------------+
|  ESP32 Receiver (firmware.ino)    |
|  ESPectre 3.2.2 CSI Engine        |
+-----------------+-----------------+
                  |  USB Serial (115200 baud)
                  |  ESPECTRE,<ready>,<cal>,<motion>,<score>,<thresh>,<rssi>,<ch>
                  v
+-----------------------------------+
|  Python FastAPI Backend (main.py) |
|  Serial Reader + REST + /ws/csi   |
+-----------------+-----------------+
                  |  WebSocket JSON stream (10 Hz)
                  v
+-----------------------------------+
|  React Dashboard (Dashboard.jsx)  |
|  Time-Series Line Graph & Controls|
+-----------------------------------+
```

---

## Repository Structure

```text
AirGestures/
├── README.md
├── .gitignore
├── firmware/
│   ├── firmware.ino                  # ESP32 Arduino firmware integrating ESPectre
│   └── README.md                     # Firmware build and upload notes
├── backend/
│   ├── main.py                       # FastAPI service, serial I/O, WebSocket broadcaster
│   ├── test_main.py                  # Unit and API integration tests
│   └── requirements.txt              # Python package dependencies
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js                # Development proxy (/api, /ws -> 127.0.0.1:8000)
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── css/
        │   └── app.css               # Application stylesheet
        ├── components/
        │   └── MotionChart.jsx       # Time-series SVG line graph component
        └── pages/
            └── Dashboard.jsx         # Monitoring & calibration interface
```

---

## Prerequisites

### Hardware
- **Microcontroller:** 1 × ESP32 development board (ESP32, ESP32-S3, ESP32-C3, or ESP32-C6)
- **Connectivity:** USB data cable and a **2.4 GHz** Wi-Fi router or mobile hotspot

### Software
- **Firmware Toolchain:** Arduino IDE (with `esp32` board core `3.3.x`+ and `ESPectre` `3.2.2`) or `arduino-cli`
- **Backend Runtime:** Python `3.10+`
- **Frontend Runtime:** Node.js `18+` and `npm`

---

## Quick Start

### 1. Configure and Flash the ESP32

Update `WIFI_SSID` and `WIFI_PASS` in [firmware/firmware.ino](firmware/firmware.ino) to match your **2.4 GHz** network:

```cpp
const char *WIFI_SSID = "Devang";
const char *WIFI_PASS = "Devang@123";
```

Build and upload using **Arduino CLI** (replace `COM8` with your serial port):

```powershell
arduino-cli lib install ESPectre
arduino-cli compile --fqbn esp32:esp32:esp32 firmware
arduino-cli upload --fqbn esp32:esp32:esp32 --port COM8 firmware
```

*(Alternatively, open `firmware/firmware.ino` in Arduino IDE, install **ESPectre** via Library Manager, select **ESP32 Dev Module** and your COM port, and click **Upload**. Close Serial Monitor afterward so the port remains free.)*

### 2. Start the Backend Service

```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Start the Frontend Application

```powershell
cd frontend
npm install
npm run dev
```

Navigate to **http://127.0.0.1:5173/**, select your COM port, and click **Start**.

---

## Operational Workflow

1. **Placement:** Position the ESP32 and 2.4 GHz Wi-Fi source **1–3 meters apart** in an indoor room; movement near the direct path between them produces the strongest signal modulation.
2. **Calibration:** Upon connection, the status transitions through `WAITING` → `CALIBRATING` → **`STILL`**. Keep the room unoccupied or motionless during calibration so the baseline reflects quiet conditions.
3. **Monitoring:** As a person moves near the link, the **Movement** metric spikes above the **Threshold** line on the **Time-Series Line Graph** (`Blue`: Movement Score, `Orange Dashed`: Threshold) and switches the state indicator to **`MOTION`**.
4. **Tuning:** Adjust sensitivity in real time using the **Threshold** slider (`0.05`–`0.95`), or trigger **Recalibrate** if the physical environment changes.

---

## Interface Specification

### Serial Telemetry (`115200` baud)

| Direction | Frame Format | Description |
|---|---|---|
| **ESP32 → Host** | `ESPECTRE,<ready>,<calibrating>,<motion>,<movement>,<threshold>,<rssi>,<channel>` | Emitted every `100 ms` with state flags, `[0, 1]` movement metric, active threshold, RSSI (dBm), and channel |
| **Host → ESP32** | `RECALIBRATE\n` | Triggers runtime recalibration |
| **Host → ESP32** | `THRESHOLD:<float>\n` | Updates the active detection threshold on the ESP32 |

### Backend HTTP & WebSocket Endpoints (`http://127.0.0.1:8000`)

| Endpoint | Method | Description |
|---|---|---|
| `/api/ports` | `GET` | Enumerates available USB serial ports |
| `/api/stream/start` | `POST` | Opens serial stream (`{"port": "COM8", "baud": 115200}`) |
| `/api/stream/stop` | `POST` | Closes the active serial stream |
| `/api/calibrate/start` | `POST` | Issues `RECALIBRATE` to the connected ESP32 |
| `/api/threshold` | `POST` | Updates ESP32 threshold (`{"threshold": 0.35}`) |
| `/ws/csi` | `WS` | Broadcasts live state and the rolling 100-sample graph buffer at `10 Hz` |

---

## Verification

### Backend Tests
```powershell
cd backend
python -m pytest test_main.py -v
```

### Frontend Production Build
```powershell
cd frontend
npm run build
```

---

## Known Limitations & Troubleshooting

### System Boundaries
- **Environmental Drift:** Changes to furniture, open/closed doors, ceiling fans, or neighboring Wi-Fi traffic alter baseline multipath; recalibrate after room changes.
- **Motionless Targets:** Static human presence produces minimal CSI variance and is inherently difficult to distinguish from an empty room.
- **Single-Link Scope:** A single TX–RX link detects movement reliably but does not resolve left/right direction, track multiple individuals, or perform pose estimation.
- **Privacy Notice:** Because passive RF sensing operates without visual indicators, notify room occupants whenever sensing is active.

### Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `Wrong boot mode detected (0x13)` | Board did not enter UART bootloader | Hold **BOOT**, tap **EN / RST**, release **BOOT**, and re-run upload |
| Status remains `WAITING` | Wrong credentials or 5 GHz hotspot | Verify `WIFI_SSID` / `WIFI_PASS` and ensure the AP/hotspot uses **2.4 GHz** |
| Board resets on serial connect | CH340 DTR/RTS auto-reset pulse | Handled in `backend/main.py` (`dtr = False`, `rts = False` before `open()`) |
| `PermissionError` on COM port | Port locked by another application | Close Arduino Serial Monitor or other serial terminals before clicking **Start** |
