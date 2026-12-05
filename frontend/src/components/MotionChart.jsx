import React from 'react';

export default function MotionChart({ history, threshold }) {
  const width = 600;
  const height = 160;
  const list = history || [];

  const points = [];
  for (let i = 0; i < list.length; i++) {
    const x = list.length > 1 ? 10 + (i / (list.length - 1)) * (width - 20) : 10;
    const score = Math.min(1, Math.max(0, list[i].score || 0));
    const y = height - 15 - score * (height - 30);
    points.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }

  let lineY = null;
  if (threshold != null) {
    const t = Math.min(1, Math.max(0, threshold));
    lineY = height - 15 - t * (height - 30);
  }

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart">
      {lineY != null && (
        <line x1="10" y1={lineY} x2={width - 10} y2={lineY} stroke="#f59e0b" strokeDasharray="5 4" />
      )}
      {list.length > 1 && (
        <polyline fill="none" stroke="#38bdf8" strokeWidth="2" points={points.join(' ')} />
      )}
    </svg>
  );
}
