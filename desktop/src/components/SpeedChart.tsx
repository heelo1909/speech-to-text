// Time to type for each recent dictation: one series, one axis, a faint grid, a soft wash
// under the line, and a tooltip on hover. The data is real; it fills in as you dictate.

import { useState } from "react";
import type { Entry } from "../lib/bridge";
import { words } from "../lib/store";

const W = 400, H = 124, L = 52, R = 18, T = 16, B = 14;
const MAX_POINTS = 30;

export function SpeedChart({ history }: { history: Entry[] }) {
  const [hover, setHover] = useState(-1);
  const entries = history.slice(0, MAX_POINTS).reverse();     // oldest first
  const top = Math.max(0.5, Math.ceil(Math.max(0, ...entries.map((e) => e.latency)) * 4) / 4);
  const pw = W - L - R, ph = H - T - B;
  const pts = entries.map((e, i) => ({
    x: entries.length === 1 ? L + pw / 2 : L + 6 + ((pw - 12) * i) / (entries.length - 1),
    y: T + ph - (ph * e.latency) / top,
  }));
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = pts.length > 1 ? `${line} L${pts[pts.length - 1].x},${T + ph} L${pts[0].x},${T + ph} Z` : "";
  const recent = entries.slice(-5).map((e) => `${e.latency.toFixed(2)} seconds`).join(", ");

  function onMove(ev: React.MouseEvent<SVGSVGElement>) {
    if (!pts.length) return;
    const box = ev.currentTarget.getBoundingClientRect();
    const x = ((ev.clientX - box.left) / box.width) * W;
    let best = 0;
    pts.forEach((p, i) => { if (Math.abs(p.x - x) < Math.abs(pts[best].x - x)) best = i; });
    setHover(Math.abs(pts[best].x - x) <= 16 ? best : -1);
  }

  const h = hover >= 0 ? entries[hover] : null;
  return (
    <div className="speed-chart">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" onMouseMove={onMove} onMouseLeave={() => setHover(-1)}
           role="img" aria-label={entries.length ? `Time to type for recent dictations: ${recent}` : "No dictations yet"}>
        <defs>
          <linearGradient id="wash" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#3EE6FF" stopOpacity="0.18" /><stop offset="1" stopColor="#3EE6FF" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((f) => {
          const y = T + ph - ph * f;
          return (
            <g key={f}>
              <line x1={L} x2={W - R} y1={y} y2={y} stroke="#28356F" strokeOpacity={f === 0 ? 1 : 0.7} />
              <text x={L - 10} y={y} textAnchor="end" dominantBaseline="middle" className="axis">
                {f ? `${+(top * f).toPrecision(2)} s` : "0"}
              </text>
            </g>
          );
        })}
        {entries.length === 0 ? (
          <text x={L + pw / 2} y={T + ph / 2} textAnchor="middle" dominantBaseline="middle" className="empty">
            Your speed shows up here after your first dictation.
          </text>
        ) : (
          <>
            {area && <path d={area} fill="url(#wash)" />}
            <path d={line} fill="none" stroke="#3EE6FF" strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            {pts.map((p, i) => (
              <circle key={i} cx={p.x} cy={p.y} r={i === hover ? 4.5 : 4}
                      fill={i === hover ? "#EEF1FF" : "#3EE6FF"} stroke="#121B42" strokeWidth="2" />
            ))}
          </>
        )}
      </svg>
      {h && (
        <div className="chart-tip" style={{ left: `${(pts[hover].x / W) * 100}%`, top: `${(pts[hover].y / H) * 100}%` }}>
          {new Date(h.time * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}<br />
          {h.latency.toFixed(2)} s to type<br />{words(h)} words
        </div>
      )}
    </div>
  );
}
