import asyncio
import csv
import os
import threading
import time
from collections import deque

import serial
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from serial.tools import list_ports

from ml import load_model, predict_window, train_from_csvs

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

lock = threading.Lock()
running = False
stop_flag = False
ser = None
reader_thread = None
last_error = None

state_text = "OFFLINE"
movement = 0.0
threshold = 0.35
rssi = None
history = deque(maxlen=100)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
rec_file = None
rec_writer = None
rec_label = ""
rec_count = 0
ml_model = load_model()
prediction = {"label": None, "confidence": 0.0}


def close_recording():
    global rec_file, rec_writer, rec_label
    if rec_file is not None:
        rec_file.close()
        rec_file = None
        rec_writer = None
    rec_label = ""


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


def serial_reader(conn):
    global running, ser, last_error, state_text, movement, threshold, rssi, rec_count, prediction
    try:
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
                history.append({"score": movement, "threshold": threshold, "rssi": rssi})
                if rec_writer is not None:
                    rec_writer.writerow([round(time.time(), 3), rec_label, state_text, movement, threshold, rssi if rssi is not None else ""])
                    rec_file.flush()
                    rec_count += 1
                hist_copy = list(history)
                model_ref = ml_model
            pred = predict_window(model_ref, hist_copy)
            with lock:
                prediction = pred
    except Exception as exc:
        with lock:
            last_error = str(exc)
            running = False
            state_text = "OFFLINE"
    finally:
        try:
            conn.close()
        except Exception:
            pass
        with lock:
            close_recording()
            if ser is conn:
                ser = None
                running = False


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
            "recording": {"active": rec_writer is not None, "label": rec_label, "samples": rec_count},
            "prediction": prediction,
        }


class RecordReq(BaseModel):
    label: str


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
    global running, stop_flag, last_error, prediction, ser, reader_thread, state_text
    stop_stream()
    conn = serial.Serial()
    conn.port = req.port
    conn.baudrate = req.baud
    conn.timeout = 0.5
    conn.dtr = False
    conn.rts = False
    try:
        conn.open()
    except Exception as exc:
        with lock:
            last_error = str(exc)
            running = False
            state_text = "OFFLINE"
        raise HTTPException(status_code=400, detail=str(exc))

    with lock:
        ser = conn
        stop_flag = False
        running = True
        last_error = None
        history.clear()
        prediction = {"label": None, "confidence": 0.0}
    reader_thread = threading.Thread(target=serial_reader, args=(conn,), daemon=True)
    reader_thread.start()
    return snapshot()


@app.post("/api/stream/stop")
def stop_stream():
    global running, stop_flag, prediction, reader_thread
    stop_flag = True
    if reader_thread is not None and reader_thread.is_alive():
        reader_thread.join(timeout=1.0)
    reader_thread = None
    with lock:
        running = False
        close_recording()
        prediction = {"label": None, "confidence": 0.0}
    return snapshot()


@app.post("/api/record/start")
def start_record(req: RecordReq):
    global rec_file, rec_writer, rec_label, rec_count
    label = "".join(c for c in req.label.strip().lower() if c.isalnum() or c in "-_")
    if not label:
        raise HTTPException(status_code=400, detail="Enter a valid label")
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, f"{label}_{int(time.time())}.csv")
    with lock:
        close_recording()
        rec_file = open(path, "w", newline="")
        rec_writer = csv.writer(rec_file)
        rec_writer.writerow(["timestamp", "label", "state", "movement", "threshold", "rssi"])
        rec_label = label
        rec_count = 0
    return snapshot()


@app.post("/api/record/stop")
def stop_record():
    with lock:
        close_recording()
    return snapshot()


@app.post("/api/ml/train")
def train_ml():
    global ml_model
    try:
        summary = train_from_csvs()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    with lock:
        ml_model = load_model()
    return summary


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
