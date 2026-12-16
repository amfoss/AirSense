from fastapi.testclient import TestClient

import main
import ml


def test_parse_line():
    pkt = main.parse_line("ESPECTRE,1,0,1,0.6250,0.3500,-48,6")
    assert pkt is not None
    assert pkt["motion"] is True
    assert pkt["movement"] == 0.625
    assert pkt["threshold"] == 0.35
    assert pkt["rssi"] == -48


def test_ports_endpoint():
    with TestClient(main.app) as client:
        res = client.get("/api/ports")
        assert res.status_code == 200
        assert "ports" in res.json()


def test_start_stream_invalid_port():
    with TestClient(main.app) as client:
        res = client.post("/api/stream/start", json={"port": "/dev/no_such_port_1234", "baud": 115200})
        assert res.status_code == 400
        assert "detail" in res.json()


def test_record_start_and_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA_DIR", str(tmp_path))
    with TestClient(main.app) as client:
        bad = client.post("/api/record/start", json={"label": "!!!"})
        assert bad.status_code == 400

        res = client.post("/api/record/start", json={"label": "Walking"})
        assert res.status_code == 200
        assert res.json()["recording"]["active"] is True
        assert res.json()["recording"]["label"] == "walking"

        stop = client.post("/api/record/stop")
        assert stop.status_code == 200
        assert stop.json()["recording"]["active"] is False

    files = list(tmp_path.glob("walking_*.csv"))
    assert len(files) == 1


def test_ml_features_and_train(tmp_path):
    feats = ml.make_features([0.1, 0.2, 0.3, 0.4])
    assert len(feats) == 5
    assert feats[1] == 0.1
    assert feats[2] == 0.4

    for label, vals in [("empty", [0.01] * 15), ("walking", [0.7, 0.9, 0.5, 0.85] * 4)]:
        p = tmp_path / f"{label}_1.csv"
        lines = ["timestamp,label,state,movement,threshold,rssi"]
        for i, v in enumerate(vals):
            lines.append(f"{i * 0.1},{label},STILL,{v},0.35,-45")
        p.write_text("\n".join(lines) + "\n")

    model_path = tmp_path / "model.joblib"
    summary = ml.train_from_csvs(data_dir=str(tmp_path), model_path=str(model_path))
    assert summary["classes"] == ["empty", "walking"]
    assert summary["windows"] >= 4

    model = ml.load_model(str(model_path))
    pred = ml.predict_window(model, [{"score": 0.01} for _ in range(ml.WINDOW_SIZE)])
    assert pred["label"] == "empty"
