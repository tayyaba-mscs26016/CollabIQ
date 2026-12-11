// Lightweight SVG charts: thin marks, recessive grid, hover tooltips, legends for 2+ series.
// Series colours use the validated categorical order (--series-1, --series-2).
import { useEffect, useRef, useState } from 'react';

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(600);
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

const niceMax = (v) => {
  if (!v || v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  const n = v / p;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p;
};
const ticks = (max, n = 4) => Array.from({ length: n + 1 }, (_, i) => (max / n) * i);
export const SERIES = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)'];
const fmtN = (v) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1)}k` : Number.isInteger(v) ? `${v}` : v.toFixed(1));

function Tooltip({ x, y, w, children }) {
  const left = Math.min(Math.max(x + 12, 4), w - 170);
  return (
    <div className="absolute pointer-events-none z-10 rounded-xl px-3 py-2 text-xs shadow-xl border border-c"
      style={{ left, top: Math.max(y - 10, 0), background: 'var(--surface-solid)', minWidth: 140 }}>{children}</div>
  );
}

export function Legend({ items }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-muted">
      {items.map((i) => (
        <span key={i.label} className="inline-flex items-center gap-2">
          <span className="inline-block" style={{ width: 14, height: i.dashed ? 0 : 3, borderTop: i.dashed ? `2px dashed ${i.color}` : 'none', background: i.dashed ? 'none' : i.color, borderRadius: 2, opacity: i.band ? 0.35 : 1, ...(i.band ? { height: 10 } : {}) }} />
          {i.label}
        </span>
      ))}
    </div>
  );
}

/** Line/area chart with optional uncertainty band and crosshair tooltip. */
export function LineChart({ data, x, series, band, height = 240, fmtX = (v) => v, fmtY = fmtN, area = true, yLabel, markers, refLine }) {
  const [ref, w] = useWidth();
  const [hover, setHover] = useState(null);
  const m = { t: 12, r: 12, b: 26, l: 40 };
  const iw = w - m.l - m.r, ih = height - m.t - m.b;
  const vals = data.flatMap((d) => [...series.map((s) => d[s.key]), band ? d[band.high] : null]).filter((v) => v != null);
  const ymax = niceMax(Math.max(...vals, 0) * 1.08);
  const X = (i) => m.l + (data.length <= 1 ? iw / 2 : (i / (data.length - 1)) * iw);
  const Y = (v) => m.t + ih - (v / ymax) * ih;
  const path = (k) => data.map((d, i) => (d[k] == null ? null : `${X(i)},${Y(d[k])}`)).filter(Boolean).join(' L');
  const every = Math.ceil(data.length / Math.max(2, Math.floor(iw / 70)));
  const colors = SERIES;
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.round(((e.clientX - r.left - m.l) / iw) * (data.length - 1));
    setHover(Math.max(0, Math.min(data.length - 1, i)));
  };
  if (!data.length) return <div style={{ height }} />;
  return (
    <div ref={ref} className="relative w-full select-none">
      <svg width={w} height={height} onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img" aria-label={yLabel || 'line chart'}>
        <defs>
          {series.map((s, si) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={colors[si]} stopOpacity="0.28" /><stop offset="100%" stopColor={colors[si]} stopOpacity="0" />
            </linearGradient>
          ))}
        </defs>
        {ticks(ymax).map((t) => (
          <g key={t}>
            <line x1={m.l} x2={w - m.r} y1={Y(t)} y2={Y(t)} stroke="var(--grid)" />
            <text x={m.l - 8} y={Y(t) + 4} textAnchor="end" fontSize="10.5" fill="var(--faint)" className="tnum">{fmtY(t)}</text>
          </g>
        ))}
        {data.map((d, i) => (i % every === 0 ? <text key={i} x={X(i)} y={height - 6} textAnchor={i === 0 ? 'start' : i >= data.length - every ? 'end' : 'middle'} fontSize="10.5" fill="var(--faint)">{fmtX(d[x], i)}</text> : null))}
        {band && (
          <path d={`M${data.map((d, i) => `${X(i)},${Y(d[band.high])}`).join(' L')} L${[...data].reverse().map((d, i) => `${X(data.length - 1 - i)},${Y(d[band.low])}`).join(' L')} Z`}
            fill={colors[0]} opacity="0.13" />
        )}
        {series.map((s, si) => (
          <g key={s.key}>
            {area && si === 0 && series.length === 1 && <path d={`M${X(0)},${Y(0)} L${path(s.key)} L${X(data.length - 1)},${Y(0)} Z`} fill={`url(#g-${s.key})`} />}
            <path d={`M${path(s.key)}`} fill="none" stroke={colors[si]} strokeWidth="2" strokeDasharray={s.dashed ? '5 4' : undefined} strokeLinejoin="round" strokeLinecap="round" />
          </g>
        ))}
        {refLine && refLine.index >= 0 && refLine.index < data.length && (
          <g>
            <line x1={X(refLine.index)} x2={X(refLine.index)} y1={m.t} y2={m.t + ih} stroke="var(--text)" strokeOpacity="0.45" strokeDasharray="2 3" />
            <text x={X(refLine.index) - 4} y={m.t + 10} textAnchor="end" fontSize="10.5" fill="var(--muted)">{refLine.label}</text>
          </g>
        )}
        {markers?.map((mk) => (
          <g key={mk.index}>
            <circle cx={X(mk.index)} cy={Y(data[mk.index][series[0].key])} r="5" fill={colors[0]} stroke="var(--surface-solid)" strokeWidth="2" />
          </g>
        ))}
        {hover != null && (
          <g>
            <line x1={X(hover)} x2={X(hover)} y1={m.t} y2={m.t + ih} stroke="var(--border-strong)" strokeDasharray="3 3" />
            {series.map((s, si) => data[hover][s.key] != null && (
              <circle key={s.key} cx={X(hover)} cy={Y(data[hover][s.key])} r="4.5" fill={colors[si]} stroke="var(--surface-solid)" strokeWidth="2" />
            ))}
          </g>
        )}
      </svg>
      {hover != null && (
        <Tooltip x={X(hover)} y={Y(data[hover][series[0].key] ?? 0)} w={w}>
          <div className="font-semibold mb-1">{fmtX(data[hover][x], hover, true)}</div>
          {series.map((s, si) => (
            <div key={s.key} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-muted"><span className="w-2 h-2 rounded-full" style={{ background: colors[si] }} />{s.label}</span>
              <span className="font-semibold tnum">{data[hover][s.key] != null ? fmtY(data[hover][s.key]) : '—'}</span>
            </div>
          ))}
          {band && <div className="text-faint mt-1 tnum">{band.label}: {fmtY(data[hover][band.low])}–{fmtY(data[hover][band.high])}</div>}
        </Tooltip>
      )}
    </div>
  );
}

/** Vertical bars, rounded data-end, per-bar tooltip; optional highlighted indices. */
export function BarChart({ data, x, y, height = 220, fmtX = (v) => v, fmtY = fmtN, highlight = [], label = 'Value', color = 'var(--series-1)' }) {
  const [ref, w] = useWidth();
  const [hover, setHover] = useState(null);
  const m = { t: 12, r: 8, b: 26, l: 36 };
  const iw = w - m.l - m.r, ih = height - m.t - m.b;
  const ymax = niceMax(Math.max(...data.map((d) => d[y] || 0), 0) * 1.1);
  const bw = iw / Math.max(data.length, 1);
  const barW = Math.max(4, Math.min(34, bw - 6));
  const Y = (v) => m.t + ih - (v / ymax) * ih;
  const every = Math.ceil(data.length / Math.max(2, Math.floor(iw / 44)));
  return (
    <div ref={ref} className="relative w-full select-none">
      <svg width={w} height={height} role="img" aria-label={label}>
        {ticks(ymax).map((t) => (
          <g key={t}>
            <line x1={m.l} x2={w - m.r} y1={Y(t)} y2={Y(t)} stroke="var(--grid)" />
            <text x={m.l - 8} y={Y(t) + 4} textAnchor="end" fontSize="10.5" fill="var(--faint)" className="tnum">{fmtY(t)}</text>
          </g>
        ))}
        {data.map((d, i) => {
          const v = d[y] || 0, cx = m.l + bw * i + bw / 2, top = Y(v), h = m.t + ih - top;
          const r = Math.min(4, barW / 2, h);
          const hl = highlight.includes(i);
          return (
            <g key={i} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={m.l + bw * i} y={m.t} width={bw} height={ih} fill="transparent" />
              {h > 0 && <path d={`M${cx - barW / 2},${m.t + ih} V${top + r} Q${cx - barW / 2},${top} ${cx - barW / 2 + r},${top} H${cx + barW / 2 - r} Q${cx + barW / 2},${top} ${cx + barW / 2},${top + r} V${m.t + ih} Z`}
                fill={hl ? 'var(--series-2)' : color} opacity={hover == null || hover === i ? 1 : 0.45} style={{ transition: 'opacity .15s' }} />}
              {i % every === 0 && <text x={cx} y={height - 6} textAnchor="middle" fontSize="10.5" fill="var(--faint)">{fmtX(d[x], i)}</text>}
            </g>
          );
        })}
      </svg>
      {hover != null && (
        <Tooltip x={m.l + bw * hover + bw / 2} y={Y(data[hover][y] || 0) - 30} w={w}>
          <div className="font-semibold">{fmtX(data[hover][x], hover, true)}</div>
          <div className="flex justify-between gap-4"><span className="text-muted">{label}</span><span className="font-semibold tnum">{fmtY(data[hover][y] || 0)}</span></div>
          {highlight.includes(hover) && <div className="text-faint mt-0.5">Peak hour</div>}
        </Tooltip>
      )}
    </div>
  );
}

/** Horizontal meter bars for rankings (services, counters, utilization). */
export function MeterList({ items, max, fmt = fmtN, color = 'var(--series-1)' }) {
  const mx = max ?? Math.max(...items.map((i) => i.value || 0), 1);
  return (
    <div className="space-y-3.5">
      {items.map((i) => (
        <div key={i.label} title={`${i.label}: ${fmt(i.value || 0)}`}>
          <div className="flex justify-between text-xs mb-1.5"><span className="font-medium truncate pr-3">{i.label}</span><span className="tnum text-muted shrink-0">{fmt(i.value || 0)}{i.extra && <span className="text-faint"> · {i.extra}</span>}</span></div>
          <div className="h-2 rounded-full surface-2 overflow-hidden">
            <div className="h-full rounded-full transition-all duration-700" style={{ width: `${Math.max(2, ((i.value || 0) / mx) * 100)}%`, background: color }} />
          </div>
        </div>
      ))}
    </div>
  );
}

/** Weekday × hour heatmap — single-hue sequential ramp. */
export function Heatmap({ cells, hours = [9, 10, 11, 12, 13, 14, 15, 16, 17] }) {
  const [hover, setHover] = useState(null);
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const max = Math.max(...cells.map((c) => c.customers), 1);
  const get = (d, h) => cells.find((c) => c.weekday === d && c.hour === h)?.customers || 0;
  return (
    <div className="relative">
      <div className="grid gap-[3px]" style={{ gridTemplateColumns: `36px repeat(${hours.length}, minmax(0,1fr))` }}>
        <div />
        {hours.map((h) => <div key={h} className="text-[10px] text-faint text-center pb-1">{String(h).padStart(2, '0')}</div>)}
        {days.map((d, di) => (
          <div key={d} className="contents">
            <div className="text-[10.5px] text-faint flex items-center">{d}</div>
            {hours.map((h) => {
              const v = get(di, h);
              const t = v / max;
              return (
                <div key={h} onMouseEnter={() => setHover({ d, h, v })} onMouseLeave={() => setHover(null)}
                  className="h-7 rounded-[6px] transition-transform hover:scale-110"
                  style={{ background: v ? `color-mix(in srgb, var(--series-1) ${Math.round(12 + t * 88)}%, var(--surface-2))` : 'var(--surface-2)' }} />
              );
            })}
          </div>
        ))}
      </div>
      <div className="flex items-center justify-between mt-3 text-[11px] text-faint">
        <span>{hover ? <span style={{ color: 'var(--text)' }}><b>{hover.d} {String(hover.h).padStart(2, '0')}:00</b> — {hover.v} customers</span> : 'Hover a cell for details'}</span>
        <span className="flex items-center gap-2">Fewer<span className="w-20 h-2 rounded-full" style={{ background: 'linear-gradient(90deg, color-mix(in srgb, var(--series-1) 12%, var(--surface-2)), var(--series-1))' }} />More</span>
      </div>
    </div>
  );
}

export function Sparkline({ values, width = 84, height = 26, color = 'var(--series-1)' }) {
  if (!values?.length) return null;
  const max = Math.max(...values), min = Math.min(...values);
  const pts = values.map((v, i) => `${(i / (values.length - 1 || 1)) * width},${height - 2 - ((v - min) / (max - min || 1)) * (height - 4)}`).join(' ');
  return <svg width={width} height={height} aria-hidden="true"><polyline points={pts} fill="none" stroke={color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" /></svg>;
}

/** Semi-circle gauge for a single utilization-like value (0..1). */
export function Gauge({ value, label, size = 150 }) {
  const v = Math.max(0, Math.min(1, value || 0));
  const r = size / 2 - 10, c = Math.PI * r;
  const color = v > 0.9 ? 'var(--danger)' : v > 0.75 ? 'var(--s-comm)' : 'var(--s-live)';
  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size / 2 + 12} role="img" aria-label={`${label} ${Math.round(v * 100)}%`}>
        <path d={`M10,${size / 2} A${r},${r} 0 0 1 ${size - 10},${size / 2}`} fill="none" stroke="var(--surface-2)" strokeWidth="10" strokeLinecap="round" />
        <path d={`M10,${size / 2} A${r},${r} 0 0 1 ${size - 10},${size / 2}`} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
          strokeDasharray={`${c * v} ${c}`} style={{ transition: 'stroke-dasharray .8s ease' }} />
        <text x={size / 2} y={size / 2 - 4} textAnchor="middle" fontSize="22" fontWeight="600" fill="var(--text)" className="font-display tnum">{Math.round(v * 100)}%</text>
      </svg>
      <span className="text-xs text-muted -mt-1">{label}</span>
    </div>
  );
}

/** 100% horizontal bar of shares (fixed categorical order, 2px gaps, direct labels when wide enough). */
export function ShareBar({ items, height = 30 }) {
  const [hover, setHover] = useState(null);
  const total = items.reduce((a, i) => a + (i.value || 0), 0) || 1;
  return (
    <div>
      <div className="flex w-full gap-[2px] rounded-lg overflow-hidden" style={{ height }}>
        {items.map((it, i) => {
          const pct = ((it.value || 0) / total) * 100;
          if (pct <= 0) return null;
          return (
            <div key={it.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} title={`${it.label}: ${pct.toFixed(1)}%`}
              className="h-full grid place-items-center text-[11px] font-semibold text-white transition-opacity"
              style={{ width: `${pct}%`, background: it.color || SERIES[i % SERIES.length], opacity: hover == null || hover === i ? 1 : 0.5 }}>
              {pct >= 12 ? `${Math.round(pct)}%` : ''}
            </div>
          );
        })}
      </div>
      <div className="mt-3"><Legend items={items.map((it, i) => ({ label: `${it.label} · ${(((it.value || 0) / total) * 100).toFixed(0)}%`, color: it.color || SERIES[i % SERIES.length] }))} /></div>
    </div>
  );
}

/** Contribution vs understanding scatter (integrity quadrant). x: fair-share index 0..2, y: viva 0..100. */
export function Quadrant({ points, height = 280 }) {
  const [ref, w] = useWidth();
  const [hover, setHover] = useState(null);
  const m = { t: 14, r: 16, b: 34, l: 44 };
  const iw = w - m.l - m.r, ih = height - m.t - m.b;
  const X = (v) => m.l + (Math.min(v, 2) / 2) * iw, Y = (v) => m.t + ih - (v / 100) * ih;
  const zones = [[0, 0.8, 60, 100, 'Understands, little recorded work'], [0.8, 2, 60, 100, 'Contributed & understands'], [0, 0.8, 0, 60, 'At risk'], [0.8, 2, 0, 60, 'Contributed, weak viva']];
  return (
    <div ref={ref} className="relative w-full select-none">
      <svg width={w} height={height} role="img" aria-label="Contribution versus viva understanding">
        {zones.map(([x0, x1, y0, y1, label], i) => (
          <g key={label}>
            <rect x={X(x0)} y={Y(y1)} width={X(x1) - X(x0)} height={Y(y0) - Y(y1)} fill={i === 1 ? 'color-mix(in srgb, var(--s-live) 7%, transparent)' : i === 2 || i === 3 ? 'color-mix(in srgb, var(--danger) 5%, transparent)' : 'transparent'} />
            <text x={X(x0) + 8} y={Y(y1) + 16} fontSize="10.5" fill="var(--faint)">{label}</text>
          </g>
        ))}
        <line x1={X(0.8)} x2={X(0.8)} y1={m.t} y2={m.t + ih} stroke="var(--border-strong)" strokeDasharray="4 4" />
        <line x1={m.l} x2={m.l + iw} y1={Y(60)} y2={Y(60)} stroke="var(--border-strong)" strokeDasharray="4 4" />
        {[0, 0.5, 1, 1.5, 2].map((t) => <text key={t} x={X(t)} y={height - 14} textAnchor="middle" fontSize="10.5" fill="var(--faint)">{t}</text>)}
        {[0, 50, 100].map((t) => <text key={t} x={m.l - 8} y={Y(t) + 4} textAnchor="end" fontSize="10.5" fill="var(--faint)">{t}</text>)}
        <text x={m.l + iw / 2} y={height - 1} textAnchor="middle" fontSize="10.5" fill="var(--muted)">Fair-share index (1 = equal share)</text>
        {points.map((p, i) => (
          <g key={p.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            <circle cx={X(p.x)} cy={Y(p.y)} r="14" fill="transparent" />
            <circle cx={X(p.x)} cy={Y(p.y)} r="7" fill={p.color || SERIES[i % SERIES.length]} stroke="var(--surface-solid)" strokeWidth="2" />
            <text x={X(p.x) + 11} y={Y(p.y) + 4} fontSize="11" fill="var(--text)" fontWeight="600">{p.label.split(' ')[0]}</text>
          </g>
        ))}
      </svg>
      {hover != null && (
        <Tooltip x={X(points[hover].x)} y={Y(points[hover].y) - 40} w={w}>
          <div className="font-semibold">{points[hover].label}</div>
          <div className="flex justify-between gap-4"><span className="text-muted">Fair-share</span><span className="tnum font-semibold">{points[hover].x.toFixed(2)}</span></div>
          <div className="flex justify-between gap-4"><span className="text-muted">Viva</span><span className="tnum font-semibold">{Math.round(points[hover].y)}%</span></div>
        </Tooltip>
      )}
    </div>
  );
}
