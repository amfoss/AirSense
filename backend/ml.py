import csv
import glob
import os

import joblib
from sklearn.ensemble import RandomForestClassifier

WINDOW_SIZE = 10
STEP_SIZE = 5
BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
MODEL_PATH = os.path.join(BASE_DIR, "model.joblib")


def make_features(scores):
    # Turn 10 movement numbers into simple stats for ML
    avg = sum(scores) / len(scores)
    low = min(scores)
    high = max(scores)

    # Measure how fast the movement changes between readings
    diffs = []
    for i in range(1, len(scores)):
        diffs.append(abs(scores[i] - scores[i - 1]))
    avg_change = sum(diffs) / len(diffs) if diffs else 0.0

    return [avg, low, high, high - low, avg_change]


def train_from_csvs(data_dir=DATA_DIR, model_path=MODEL_PATH):
    X = []
    y = []

    for path in glob.glob(os.path.join(data_dir, "*.csv")):
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        if len(rows) < WINDOW_SIZE:
            continue

        label = rows[0]["label"]
        scores = [float(r["movement"]) for r in rows]

        for start in range(0, len(scores) - WINDOW_SIZE + 1, STEP_SIZE):
            window = scores[start : start + WINDOW_SIZE]
            X.append(make_features(window))
            y.append(label)

    if len(X) == 0:
        raise ValueError("No CSV data found to train")
    if len(set(y)) < 2:
        raise ValueError("Need at least 2 different labels to train")

    model = RandomForestClassifier(n_estimators=50, random_state=42)
    model.fit(X, y)
    joblib.dump(model, model_path)
    return {"classes": sorted(set(y)), "windows": len(X)}


def load_model(model_path=MODEL_PATH):
    if os.path.exists(model_path):
        return joblib.load(model_path)
    return None


def predict_window(model, history_items):
    if model is None or len(history_items) < WINDOW_SIZE:
        return {"label": None, "confidence": 0.0}

    recent = history_items[-WINDOW_SIZE:]
    scores = [item["score"] for item in recent]
    feats = make_features(scores)

    probs = model.predict_proba([feats])[0]
    best = probs.argmax()
    return {"label": str(model.classes_[best]), "confidence": round(float(probs[best]), 2)}


if __name__ == "__main__":
    print(train_from_csvs())
