/* Small SVG charts. No chart library, so the bundle stays light and works offline. */

export interface Series {
  key: string;
  label: string;
  color: string;
  points: { x: number; y: number | null }[];
  dashed?: boolean;
}

interface LineChartProps {
  series: Series[];
  xLabel: string;
  /** How to print an x tick, for example a day number as a date. */
  xFormat?: (x: number) => string;
  yMax?: number;
  yFormat?: (v: number) => string;
  markers?: { x: number; label: string }[];
  refLines?: { y: number; label: string; color: string }[];
  current?: number;
  height?: number;
}

export function LineChart({ series, xLabel, yMax, yFormat = (v) => v.toFixed(2), xFormat, markers = [], refLines = [], current, height = 220 }: LineChartProps) {
  const W = 640, H = height, L = 44, R = 12, T = 12, B = 34;
  const xs = series.flatMap((s) => s.points.map((p) => p.x));
  if (!xs.length) return <div className="py-8 text-center text-sm text-slate-500">No data yet</div>;
  const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1);
  const ys = series.flatMap((s) => s.points.map((p) => p.y).filter((y): y is number => y !== null));
  const top = yMax ?? Math.max(...ys, ...refLines.map((r) => r.y), 0.01) * 1.1;
  const sx = (x: number) => L + ((x - x0) / (x1 - x0)) * (W - L - R);
  const sy = (y: number) => T + (1 - y / top) * (H - T - B);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * top);
  const xticks = Array.from(new Set([0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(x0 + f * (x1 - x0)))));
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={series.map((s) => s.label).join(", ")}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={sy(t)} y2={sy(t)} stroke="#e2e8df" />
            <text x={L - 6} y={sy(t) + 4} textAnchor="end" fontSize="10" fill="#6a7971">{yFormat(t)}</text>
          </g>
        ))}
        {xticks.map((t) => (
          <text key={t} x={sx(t)} y={H - B + 14} textAnchor="middle" fontSize="10" fill="#6a7971">{xFormat ? xFormat(t) : Number.isInteger(t) ? t : t.toFixed(2)}</text>
        ))}
        <text x={(L + W - R) / 2} y={H - 4} textAnchor="middle" fontSize="10" fill="#6a7971">{xLabel}</text>
        {refLines.map((r) => (
          <g key={r.label}>
            <line x1={L} x2={W - R} y1={sy(r.y)} y2={sy(r.y)} stroke={r.color} strokeDasharray="4 3" />
            <text x={W - R - 2} y={sy(r.y) - 3} textAnchor="end" fontSize="10" fill={r.color}>{r.label}</text>
          </g>
        ))}
        {markers.filter((m) => m.x >= x0 && m.x <= x1).map((m, i) => (
          <g key={i}>
            <line x1={sx(m.x)} x2={sx(m.x)} y1={T} y2={H - B} stroke="#9a6b12" strokeDasharray="2 2" />
            <text x={sx(m.x) + 3} y={T + 10 + (i % 3) * 11} fontSize="10" fill="#9a6b12">{m.label}</text>
          </g>
        ))}
        {current !== undefined && <line x1={sx(current)} x2={sx(current)} y1={T} y2={H - B} stroke="#133a30" strokeWidth={1.5} />}
        {series.map((s) => {
          const pts = s.points.filter((p) => p.y !== null);
          const d = pts.map((p, i) => `${i ? "L" : "M"}${sx(p.x).toFixed(1)},${sy(p.y as number).toFixed(1)}`).join(" ");
          return (
            <g key={s.key}>
              <path d={d} fill="none" stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} />
              {pts.length < 30 && pts.map((p, i) => <circle key={i} cx={sx(p.x)} cy={sy(p.y as number)} r={2.5} fill={s.color} />)}
            </g>
          );
        })}
      </svg>
      <div className="mt-1 flex flex-wrap gap-4 text-xs text-slate-600">
        {series.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4" style={{ background: s.color }} />{s.label}
          </span>
        ))}
      </div>
    </div>
  );
}

/** Horizontal bars around zero, for SHAP values. */
export function ShapBars({ rows }: { rows: { label: string; value: string; shap: number }[] }) {
  const max = Math.max(...rows.map((r) => Math.abs(r.shap)), 1e-6);
  return (
    <div className="space-y-1.5">
      {rows.map((r, i) => {
        const w = (Math.abs(r.shap) / max) * 50;
        const up = r.shap > 0;
        return (
          <div key={i} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] items-center gap-3 text-xs">
            <div className="truncate text-right text-slate-700" title={`${r.label}: ${r.value}`}>
              {r.label}: <span className="font-medium">{r.value}</span>
            </div>
            <div className="relative h-4 rounded bg-slate-50">
              <div className="absolute inset-y-0 left-1/2 w-px bg-slate-300" />
              <div className={`absolute inset-y-0.5 rounded-sm ${up ? "bg-risk-high-bar" : "bg-risk-low-bar"}`}
                style={up ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />
            </div>
          </div>
        );
      })}
      <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] gap-3 text-[11px] text-slate-500">
        <div />
        <div className="flex justify-between"><span>Lowers the score</span><span>Raises the score</span></div>
      </div>
    </div>
  );
}

/** Reliability plot: mean predicted against observed rate in each bin. */
export function Reliability({ bins }: { bins: { mean_predicted: number; observed: number; n: number }[] }) {
  const W = 300, H = 260, L = 40, B = 34, T = 10, R = 10;
  const top = Math.max(0.2, ...bins.map((b) => Math.max(b.mean_predicted, b.observed))) * 1.05;
  const sx = (v: number) => L + (v / top) * (W - L - R);
  const sy = (v: number) => T + (1 - v / top) * (H - T - B);
  const maxN = Math.max(...bins.map((b) => b.n), 1);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-sm" role="img" aria-label="Reliability plot">
      {[0, 0.5, 1].map((f) => (
        <g key={f}>
          <line x1={L} x2={W - R} y1={sy(f * top)} y2={sy(f * top)} stroke="#e2e8df" />
          <text x={L - 4} y={sy(f * top) + 3} fontSize="9" textAnchor="end" fill="#6a7971">{(f * top * 100).toFixed(0)}%</text>
          <text x={sx(f * top)} y={H - B + 12} fontSize="9" textAnchor="middle" fill="#6a7971">{(f * top * 100).toFixed(0)}%</text>
        </g>
      ))}
      <line x1={sx(0)} y1={sy(0)} x2={sx(top)} y2={sy(top)} stroke="#94a3b8" strokeDasharray="4 3" />
      {bins.map((b, i) => (
        <circle key={i} cx={sx(b.mean_predicted)} cy={sy(b.observed)} r={3 + 6 * Math.sqrt(b.n / maxN)} fill="#1f7a8c" fillOpacity={0.7} />
      ))}
      <text x={(L + W) / 2} y={H - 4} fontSize="10" textAnchor="middle" fill="#6a7971">Mean relative score in bin</text>
      <text x={10} y={H / 2} fontSize="10" textAnchor="middle" fill="#6a7971" transform={`rotate(-90 10 ${H / 2})`}>Observed early readmission rate</text>
    </svg>
  );
}

export function Bars({ rows, format = (v: number) => String(v) }: { rows: { label: string; value: number }[]; format?: (v: number) => string }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <div className="space-y-1.5">
      {rows.map((r) => (
        <div key={r.label} className="grid grid-cols-[10rem_minmax(0,1fr)_3rem] items-center gap-2 text-xs">
          <div className="truncate text-slate-700" title={r.label}>{r.label}</div>
          <div className="h-3 rounded bg-slate-100"><div className="h-3 rounded bg-brand-500" style={{ width: `${(r.value / max) * 100}%` }} /></div>
          <div className="text-right tabular-nums">{format(r.value)}</div>
        </div>
      ))}
    </div>
  );
}
