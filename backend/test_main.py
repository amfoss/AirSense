from fastapi.testclient import TestClient

from main import app, parse_line


def test_parse_line():
    pkt = parse_line("ESPECTRE,1,0,1,0.6250,0.3500,-48,6")
    assert pkt is not None
    assert pkt["motion"] is True
    assert pkt["movement"] == 0.625
    assert pkt["threshold"] == 0.35
    assert pkt["rssi"] == -48


def test_ports_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/ports")
        assert res.status_code == 200
        assert "ports" in res.json()
