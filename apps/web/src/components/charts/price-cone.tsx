// Nón giá: đường phân vị 5/50/95 của FHS theo số phiên, vẽ bằng SVG thuần.
type Path = { p5: number[]; p50: number[]; p95: number[] };
const W = 640, H = 260, L = 64, R = 16, T = 14, B = 30;
const vnd = (v: number) => new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(v);

export function PriceCone({ lastClose, path, band }: { lastClose: number; path: Path; band?: { lower: number; upper: number; session: number } }) {
  const n = path.p50.length;
  const all = [lastClose, ...path.p5, ...path.p95, ...(band ? [band.lower, band.upper] : [])];
  const lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08 || 1;
  const y0 = lo - pad, y1 = hi + pad;
  const x = (i: number) => L + (i / Math.max(1, n)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  const line = (a: number[]) => [`M${x(0)} ${y(lastClose)}`, ...a.map((v, i) => `L${x(i + 1)} ${y(v)}`)].join("");
  const area = [`M${x(0)} ${y(lastClose)}`, ...path.p95.map((v, i) => `L${x(i + 1)} ${y(v)}`), ...[...path.p5].reverse().map((v, i) => `L${x(n - i)} ${y(v)}`), "Z"].join("");
  const ticks = [0, 1, 2, 3, 4].map(k => y0 + ((y1 - y0) * k) / 4);
  const steps = [0, Math.round(n / 4), Math.round(n / 2), Math.round((3 * n) / 4), n].filter((v, i, a) => a.indexOf(v) === i);
  return <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Nón giá dự phóng theo FHS" style={{ width: "100%", height: "auto", display: "block" }}>
    {ticks.map(t => <g key={t}><line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth="1" strokeDasharray="2 4"/><text x={L - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="var(--muted)" fontFamily="var(--font-mono)">{vnd(t)}</text></g>)}
    {steps.map(s => <text key={s} x={x(s)} y={H - 8} textAnchor="middle" fontSize="11" fill="var(--muted)" fontFamily="var(--font-mono)">{s === 0 ? "T" : `T+${s}`}</text>)}
    <path d={area} fill="var(--accent)" fillOpacity=".14"/>
    <path d={line(path.p95)} fill="none" stroke="var(--positive)" strokeWidth="1.5" strokeDasharray="4 3"/>
    <path d={line(path.p5)} fill="none" stroke="var(--negative)" strokeWidth="1.5" strokeDasharray="4 3"/>
    <path d={line(path.p50)} fill="none" stroke="var(--accent)" strokeWidth="2"/>
    {band && <g><line x1={x(band.session)} x2={x(band.session)} y1={y(band.upper)} y2={y(band.lower)} stroke="var(--neutral)" strokeWidth="3"/><circle cx={x(band.session)} cy={y(band.upper)} r="3" fill="var(--neutral)"/><circle cx={x(band.session)} cy={y(band.lower)} r="3" fill="var(--neutral)"/></g>}
    <circle cx={x(0)} cy={y(lastClose)} r="4" fill="var(--text)"/>
  </svg>;
}
