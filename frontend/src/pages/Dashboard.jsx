import React, { useEffect, useState } from 'react';
import HumanFigure3D from '../components/HumanFigure3D';
import MotionChart from '../components/MotionChart';

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [ports, setPorts] = useState([]);
  const [port, setPort] = useState('');
  const [threshold, setThreshold] = useState(0.35);
  const [error, setError] = useState('');
  const [wsDisconnected, setWsDisconnected] = useState(false);
  const [label, setLabel] = useState('walking');

  useEffect(() => {
    let cancelled = false;
    let ws = null;
    let reconnectTimer = null;

    function loadPorts() {
      fetch('/api/ports')
        .then((res) => res.json())
        .then((info) => {
          if (!cancelled && info.ports && info.ports.length > 0) {
            setPorts(info.ports);
            setPort((prev) => prev || info.ports[0].device);
          }
        })
        .catch(() => {});
    }

    function connect() {
      if (cancelled) return;
      const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
      ws = new WebSocket(`${proto}://${window.location.host}/ws/csi`);

      ws.onopen = () => {
        if (cancelled) {
          ws.close();
          return;
        }
        setWsDisconnected(false);
        loadPorts();
      };

      ws.onmessage = (event) => {
        setData(JSON.parse(event.data));
      };

      ws.onerror = () => {
        ws.close();
      };

      ws.onclose = () => {
        if (cancelled) return;
        setWsDisconnected(true);
        reconnectTimer = setTimeout(connect, 2000);
      };
    }

    loadPorts();
    connect();

    return () => {
      cancelled = true;
      clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, []);

  const stream = data ? data.stream : {};
  const detector = data ? data.detector : {};
  const rec = data ? data.recording || {} : {};
  const pred = data ? data.prediction || {} : {};

  async function post(url, body) {
    setError('');
    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {}),
      });
      const json = await res.json();
      if (!res.ok) {
        setError(json.detail || 'Error');
      }
    } catch (e) {
      setError('Backend not reachable');
    }
  }

  let statusClass = 'status';
  if (!wsDisconnected && detector.state === 'MOTION') statusClass = 'status motion';
  if (!wsDisconnected && detector.state === 'STILL') statusClass = 'status still';

  return (
    <div className="page">
      <div className="top">
        <h1>AirSense ESPectre</h1>
        <span className={statusClass}>{wsDisconnected ? 'OFFLINE' : (detector.state || 'OFFLINE')}</span>
      </div>

      {wsDisconnected && (
        <div className="error">Disconnected / Reconnecting...</div>
      )}

      {(error || stream.last_error) && (
        <div className="error">{error || stream.last_error}</div>
      )}

      <div className="card numbers">
        <div>
          <div className="label">Movement</div>
          <div className="value">{detector.movement ?? 0}</div>
        </div>
        <div>
          <div className="label">Threshold</div>
          <div className="value">{detector.threshold ?? '--'}</div>
        </div>
        <div>
          <div className="label">RSSI</div>
          <div className="value">{stream.latest_rssi != null ? `${stream.latest_rssi} dBm` : '--'}</div>
        </div>
        <div>
          <div className="label">ML Sense</div>
          <div className="value">
            {pred.label ? `${pred.label} (${Math.round((pred.confidence || 0) * 100)}%)` : '--'}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="label" style={{ marginBottom: 8 }}>
          3D Motion View ({wsDisconnected ? 'OFFLINE' : (detector.state || 'OFFLINE')})
        </div>
        <HumanFigure3D state={wsDisconnected ? 'OFFLINE' : (detector.state || 'OFFLINE')} />
      </div>

      <div className="card">
        <div className="label" style={{ marginBottom: 8 }}>
          Time-Series Line Graph: Wi-Fi CSI Movement Score (Blue) vs Threshold (Orange Dashed)
        </div>
        <MotionChart history={data ? data.score_history : []} threshold={detector.threshold} />
      </div>

      <div className="card row">
        <select value={port} onChange={(e) => setPort(e.target.value)}>
          {ports.length === 0 && <option value="">No serial ports</option>}
          {ports.map((p) => (
            <option key={p.device} value={p.device}>{p.device}</option>
          ))}
        </select>

        {!stream.running ? (
          <button disabled={!port} onClick={() => post('/api/stream/start', { mode: 'serial', port: port, baud: 115200 })}>
            Start
          </button>
        ) : (
          <button className="stop" onClick={() => post('/api/stream/stop')}>
            Stop
          </button>
        )}

        <button disabled={!stream.running} onClick={() => post('/api/calibrate/start')}>
          Recalibrate
        </button>
      </div>

      <div className="card row">
        <select value={label} onChange={(e) => setLabel(e.target.value)} disabled={rec.active}>
          <option value="empty">empty</option>
          <option value="standing">standing</option>
          <option value="walking">walking</option>
          <option value="sitting">sitting</option>
          <option value="waving">waving</option>
        </select>
        {!rec.active ? (
          <button disabled={!stream.running} onClick={() => post('/api/record/start', { label })}>
            Record
          </button>
        ) : (
          <button className="stop" onClick={() => post('/api/record/stop')}>
            Stop Rec ({rec.samples || 0})
          </button>
        )}
        <button disabled={rec.active} onClick={() => post('/api/ml/train')}>
          Train ML
        </button>
      </div>

      <div className="card row">
        <span>Threshold: {Number(threshold).toFixed(2)}</span>
        <input
          type="range"
          min="0.05"
          max="0.95"
          step="0.05"
          value={threshold}
          onChange={(e) => {
            setThreshold(e.target.value);
            post('/api/threshold', { threshold: Number(e.target.value) });
          }}
        />
      </div>
    </div>
  );
}
