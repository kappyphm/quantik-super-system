// Nụ cười biến động SVI: IV theo giá thực hiện so với giá cơ sở; mỗi kỳ hạn một đường, điểm thị trường tô màu theo định giá CW.
export type SmileSlice = { expiry: string; curve: { k: number; iv: number }[] };
export type SmilePoint = { expiry: string; k: number; iv: number; strike?: number };
export type PointValuation = "rich" | "cheap" | "fair" | undefined;
const W = 720, H = 320, L = 66, R = 18, T = 16, B = 52;
const curveColors = ["var(--info)", "var(--model)", "var(--cyan)", "var(--neutral)"];
const pointColor: Record<string, string> = { rich: "var(--negative)", cheap: "var(--positive)", fair: "var(--info)" };
const pct = (v: number) => `${Math.round(v * 100)}%`;
const day = (v: string) => v.split("-").reverse().join("/");
const nice = (lo: number, hi: number, step: number) => { const a: number[] = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) a.push(v); return a; };

export function SmileChart({ slices, points, valuation }: { slices: SmileSlice[]; points: SmilePoint[]; valuation?: (p: SmilePoint) => PointValuation }) {
  const ks = [...slices.flatMap(s => s.curve.map(p => p.k)), ...points.map(p => p.k)];
  const ivs = [...slices.flatMap(s => s.curve.map(p => p.iv)), ...points.map(p => p.iv)];
  if (!ks.length) return null;
  const mon = (k: number) => Math.exp(k);
  const m0 = mon(Math.min(...ks)), m1 = mon(Math.max(...ks));
  const v0 = Math.max(0, Math.floor((Math.min(...ivs) - 0.01) * 50) / 50), v1 = Math.ceil((Math.max(...ivs) + 0.01) * 50) / 50;
  const x = (k: number) => L + ((mon(k) - m0) / (m1 - m0 || 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - v0) / (v1 - v0 || 1)) * (H - T - B);
  const color = (expiry: string) => curveColors[Math.max(0, slices.findIndex(s => s.expiry === expiry)) % curveColors.length];
  const yt = nice(v0, v1, v1 - v0 > 0.12 ? 0.04 : 0.02), xt = nice(m0, m1, m1 - m0 > 0.5 ? 0.1 : 0.05);
  return <figure style={{ margin: 0 }}>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Nụ cười biến động ngầm định theo SVI" style={{ width: "100%", height: "auto", display: "block" }}>
      {yt.map(t => <g key={t}><line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeOpacity=".6"/><text x={L - 10} y={y(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)" fontFamily="var(--font-mono)">{pct(t)}</text></g>)}
      {xt.map(t => <g key={t}><line x1={L + ((t - m0) / (m1 - m0 || 1)) * (W - L - R)} x2={L + ((t - m0) / (m1 - m0 || 1)) * (W - L - R)} y1={T} y2={H - B} stroke="var(--border)" strokeOpacity=".3"/><text x={L + ((t - m0) / (m1 - m0 || 1)) * (W - L - R)} y={H - B + 18} textAnchor="middle" fontSize="12" fill="var(--muted)" fontFamily="var(--font-mono)">{pct(t)}</text></g>)}
      <text x={(L + W - R) / 2} y={H - 8} textAnchor="middle" fontSize="12" fill="var(--muted)" fontFamily="var(--font-sans)">Giá thực hiện so với giá cổ phiếu cơ sở</text>
      <text transform={`translate(14 ${(T + H - B) / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="var(--muted)" fontFamily="var(--font-sans)">Biến động ngầm định</text>
      {slices.map(s => <path key={s.expiry} d={s.curve.map((p, i) => `${i ? "L" : "M"}${x(p.k)} ${y(p.iv)}`).join("")} fill="none" stroke={color(s.expiry)} strokeWidth="2.5" strokeLinejoin="round"/>)}
      {points.map((p, i) => { const v = valuation?.(p); const c = v ? pointColor[v] : color(p.expiry); return <circle key={i} cx={x(p.k)} cy={y(p.iv)} r="5" fill={c} fillOpacity=".9" stroke="var(--surface)" strokeWidth="2"><title>{`${day(p.expiry)} · biến động ${pct(p.iv)}`}</title></circle>; })}
    </svg>
    <figcaption style={{ display: "flex", flexWrap: "wrap", gap: "6px 18px", fontSize: 13, color: "var(--muted)", marginTop: 8, alignItems: "center" }}>
      {slices.map(s => <span key={s.expiry} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}><i style={{ width: 18, height: 3, background: color(s.expiry), display: "inline-block", borderRadius: 2 }}/>Đáo hạn {day(s.expiry)}</span>)}
      {valuation && <>{(["rich", "fair", "cheap"] as const).map(k => <span key={k} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}><i style={{ width: 10, height: 10, background: pointColor[k], display: "inline-block", borderRadius: "50%" }}/>CW {k === "rich" ? "đắt" : k === "cheap" ? "rẻ" : "hợp lý"}</span>)}</>}
    </figcaption>
  </figure>;
}
