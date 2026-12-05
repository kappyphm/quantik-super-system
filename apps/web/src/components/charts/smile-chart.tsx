// Nụ cười biến động SVI: IV theo log-moneyness, mỗi kỳ hạn một đường; điểm thị trường là chấm.
export type SmileSlice = { expiry: string; curve: { k: number; iv: number }[] };
export type SmilePoint = { expiry: string; k: number; iv: number };
const W = 640, H = 280, L = 52, R = 16, T = 14, B = 34;
const colors = ["var(--accent)", "var(--positive)", "#a7bfff", "var(--neutral)", "var(--negative)"];
const pct = (v: number) => `${(v * 100).toFixed(0)}%`;
const day = (v: string) => v.split("-").reverse().join("/");

export function SmileChart({ slices, points }: { slices: SmileSlice[]; points: SmilePoint[] }) {
  const ks = [...slices.flatMap(s => s.curve.map(p => p.k)), ...points.map(p => p.k)];
  const ivs = [...slices.flatMap(s => s.curve.map(p => p.iv)), ...points.map(p => p.iv)];
  if (!ks.length) return null;
  const k0 = Math.min(...ks), k1 = Math.max(...ks), v0 = Math.max(0, Math.min(...ivs) - 0.02), v1 = Math.max(...ivs) + 0.02;
  const x = (k: number) => L + ((k - k0) / (k1 - k0 || 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - v0) / (v1 - v0 || 1)) * (H - T - B);
  const color = (expiry: string) => colors[Math.max(0, slices.findIndex(s => s.expiry === expiry)) % colors.length];
  const yt = [0, 1, 2, 3].map(i => v0 + ((v1 - v0) * i) / 3), xt = [0, 1, 2, 3, 4].map(i => k0 + ((k1 - k0) * i) / 4);
  return <figure style={{ margin: 0 }}>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Nụ cười biến động ngầm định theo SVI" style={{ width: "100%", height: "auto", display: "block" }}>
      {yt.map(t => <g key={t}><line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeDasharray="2 4"/><text x={L - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="var(--muted)" fontFamily="var(--font-mono)">{pct(t)}</text></g>)}
      {xt.map(t => <text key={t} x={x(t)} y={H - 12} textAnchor="middle" fontSize="11" fill="var(--muted)" fontFamily="var(--font-mono)">{t.toFixed(2)}</text>)}
      <text x={(L + W - R) / 2} y={H - 0.5} textAnchor="middle" fontSize="10" fill="var(--muted)">k = ln(K / F)</text>
      {slices.map(s => <path key={s.expiry} d={s.curve.map((p, i) => `${i ? "L" : "M"}${x(p.k)} ${y(p.iv)}`).join("")} fill="none" stroke={color(s.expiry)} strokeWidth="2"/>)}
      {points.map((p, i) => <circle key={i} cx={x(p.k)} cy={y(p.iv)} r="3.5" fill="var(--surface)" stroke={color(p.expiry)} strokeWidth="1.5"/>)}
    </svg>
    <figcaption style={{ display: "flex", flexWrap: "wrap", gap: "6px 18px", fontSize: 12, color: "var(--muted)", marginTop: 8 }}>
      {slices.map(s => <span key={s.expiry} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><i style={{ width: 14, height: 3, background: color(s.expiry), display: "inline-block" }}/>Đáo hạn {day(s.expiry)}</span>)}
      <span>○ Điểm thị trường</span>
    </figcaption>
  </figure>;
}
