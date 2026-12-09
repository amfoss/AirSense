import asyncio
import threading
import time
from collections import deque

import serial
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from serial.tools import list_ports

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

lock = threading.Lock()
running = False
stop_flag = False
ser = None
last_error = None

state_text = "OFFLINE"
movement = 0.0
threshold = 0.35
rssi = None
history = deque(maxlen=100)


def parse_line(line):
    text = line.strip()
    if not text.startswith("ESPECTRE,"):
        return None
    parts = text.split(",")
    if len(parts) != 8:
        return None
    try:
        ready = int(parts[1]) == 1
        calibrating = int(parts[2]) == 1
        motion = int(parts[3]) == 1
        move_val = round(float(parts[4]), 4)
        thresh_val = round(float(parts[5]), 4)
        rssi_val = int(parts[6])
    except ValueError:
        return None

    return {
        "ready": ready,
        "calibrating": calibrating,
        "motion": motion,
        "movement": move_val,
        "threshold": thresh_val,
        "rssi": None if rssi_val <= -120 else rssi_val,
    }


def serial_reader(port, baud):
    global running, ser, last_error, state_text, movement, threshold, rssi
    try:
        conn = serial.Serial()
        conn.port = port
        conn.baudrate = baud
        conn.timeout = 0.5
        conn.dtr = False
        conn.rts = False
        conn.open()

        with lock:
            ser = conn

        while not stop_flag:
            raw = conn.readline()
            if not raw:
                continue
            pkt = parse_line(raw.decode("utf-8", errors="ignore"))
            if not pkt:
                continue

            with lock:
                movement = pkt["movement"]
                threshold = pkt["threshold"]
                rssi = pkt["rssi"]
                if pkt["calibrating"]:
                    state_text = "CALIBRATING"
                elif not pkt["ready"]:
                    state_text = "WAITING"
                elif pkt["motion"]:
                    state_text = "MOTION"
                else:
                    state_text = "STILL"
                history.append({"score": movement, "threshold": threshold})
    except Exception as exc:
        with lock:
            last_error = str(exc)
            running = False
            state_text = "OFFLINE"
    finally:
        with lock:
            if ser is not None:
                ser.close()
                ser = None


def snapshot():
    with lock:
        return {
            "stream": {
                "running": running,
                "last_error": last_error,
                "latest_rssi": rssi,
            },
            "detector": {
                "state": state_text if running else "OFFLINE",
                "movement": movement,
                "threshold": threshold,
            },
            "score_history": list(history),
        }


class StartReq(BaseModel):
    port: str
    baud: int = 115200


class ThresholdReq(BaseModel):
    threshold: float


@app.get("/api/ports")
def get_ports():
    items = []
    for p in list_ports.comports():
        if p.hwid and p.hwid != "n/a":
            items.append({"device": p.device})
    return {"ports": items}


@app.post("/api/stream/start")
def start_stream(req: StartReq):
    global running, stop_flag, last_error
    stop_stream()
    with lock:
        stop_flag = False
        running = True
        last_error = None
        history.clear()
    t = threading.Thread(target=serial_reader, args=(req.port, req.baud), daemon=True)
    t.start()
    return snapshot()


@app.post("/api/stream/stop")
def stop_stream():
    global running, stop_flag
    stop_flag = True
    time.sleep(0.2)
    with lock:
        running = False
    return snapshot()


@app.post("/api/calibrate/start")
def calibrate():
    with lock:
        if ser is None or not ser.is_open:
            raise HTTPException(status_code=400, detail="Start serial stream first")
        ser.write(b"RECALIBRATE\n")
    return snapshot()


@app.post("/api/threshold")
def set_threshold(req: ThresholdReq):
    with lock:
        if ser is not None and ser.is_open:
            ser.write(f"THRESHOLD:{req.threshold:.4f}\n".encode("utf-8"))
    return {"threshold": req.threshold}


@app.websocket("/ws/csi")
async def ws_csi(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            await websocket.send_json(snapshot())
            await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        return
