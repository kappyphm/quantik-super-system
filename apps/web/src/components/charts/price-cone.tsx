"use client";
import { useId, useState } from "react";
// Nón giá: phân vị 5/50/95 của FHS theo số phiên và dải conformal, vẽ bằng SVG thuần.
type Path = { p5: number[]; p50: number[]; p95: number[] };
type Band = { horizon: number; lower: number; upper: number };
const W = 720, H = 300, L = 70, R = 18, T = 16, B = 32;
const vnd = (v: number) => new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(v);

export function PriceCone({ lastClose, path, conformal = [] }: { lastClose: number; path: Path; conformal?: Band[] }) {
  const uid = useId().replace(/:/g, "");
  const [hover, setHover] = useState<number>();
  const n = path.p50.length;
  const bands = conformal.filter(b => b.horizon <= n).sort((a, b) => a.horizon - b.horizon);
  const all = [lastClose, ...path.p5, ...path.p95, ...bands.flatMap(b => [b.lower, b.upper])];
  const lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08 || 1;
  const y0 = lo - pad, y1 = hi + pad;
  const x = (i: number) => L + (i / Math.max(1, n)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  const line = (a: number[]) => [`M${x(0)} ${y(lastClose)}`, ...a.map((v, i) => `L${x(i + 1)} ${y(v)}`)].join("");
  const area = [`M${x(0)} ${y(lastClose)}`, ...path.p95.map((v, i) => `L${x(i + 1)} ${y(v)}`), ...[...path.p5].reverse().map((v, i) => `L${x(n - i)} ${y(v)}`), "Z"].join("");
  const bandPts = [{ horizon: 0, lower: lastClose, upper: lastClose }, ...bands];
  const bandArea = bands.length ? [...bandPts.map(b => `${x(b.horizon)} ${y(b.upper)}`), ...[...bandPts].reverse().map(b => `${x(b.horizon)} ${y(b.lower)}`)].map((p, i) => `${i ? "L" : "M"}${p}`).join("") + "Z" : "";
  const ticks = [0, 1, 2, 3, 4].map(k => y0 + ((y1 - y0) * k) / 4);
  const steps = [0, Math.round(n / 4), Math.round(n / 2), Math.round((3 * n) / 4), n].filter((v, i, a) => a.indexOf(v) === i);
  const at = (i: number) => (i === 0 ? { p5: lastClose, p50: lastClose, p95: lastClose } : { p5: path.p5[i - 1], p50: path.p50[i - 1], p95: path.p95[i - 1] });
  const band = hover == null ? undefined : bands.find(b => b.horizon === hover);
  const pointer = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.max(0, Math.min(n, Math.round(((px - L) / (W - L - R)) * n))));
  };
  const h = hover == null ? undefined : at(hover);
  return <div style={{ position: "relative" }}>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Nón giá dự phóng theo FHS" style={{ width: "100%", height: "auto", display: "block", touchAction: "pan-y" }} onPointerMove={pointer} onPointerLeave={() => setHover(undefined)}>
      <defs><linearGradient id={`${uid}f`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--info)" stopOpacity=".5"/><stop offset="1" stopColor="var(--info)" stopOpacity=".06"/></linearGradient></defs>
      {ticks.map(t => <g key={t}><line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeOpacity=".55" strokeWidth="1"/><text x={L - 10} y={y(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)" fontFamily="var(--font-mono)">{vnd(t)}</text></g>)}
      {steps.map(s => <text key={s} x={x(s)} y={H - 9} textAnchor="middle" fontSize="12" fill="var(--muted)" fontFamily="var(--font-mono)">{s === 0 ? "T" : `T+${s}`}</text>)}
      <path d={area} fill={`url(#${uid}f)`}/>
      {bandArea && <path d={bandArea} fill="var(--model)" fillOpacity=".2" stroke="var(--model)" strokeOpacity=".7" strokeWidth="1"/>}
      <path d={line(path.p95)} fill="none" stroke="var(--info)" strokeWidth="1.5" strokeDasharray="5 4"/>
      <path d={line(path.p5)} fill="none" stroke="var(--info)" strokeWidth="1.5" strokeDasharray="5 4"/>
      <path d={line(path.p50)} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinejoin="round"/>
      <circle cx={x(0)} cy={y(lastClose)} r="4.5" fill="var(--text)" stroke="var(--surface)" strokeWidth="2"/>
      {hover != null && h && <g pointerEvents="none"><line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="var(--border-strong)" strokeDasharray="3 3"/>
        {[h.p95, h.p50, h.p5].map((v, i) => <circle key={i} cx={x(hover)} cy={y(v)} r="4" fill={i === 1 ? "var(--accent)" : "var(--info)"} stroke="var(--surface)" strokeWidth="2"/>)}</g>}
    </svg>
    {hover != null && h && <div role="status" style={{ position: "absolute", top: 8, left: `${(x(hover) / W) * 100}%`, transform: `translateX(${hover > n * 0.65 ? "-105%" : "8%"})`, pointerEvents: "none", background: "var(--overlay)", border: "1px solid var(--border-strong)", borderRadius: 8, padding: "8px 12px", font: "400 13px/1.6 var(--font-mono)", boxShadow: "0 12px 30px -10px #000a", whiteSpace: "nowrap", color: "var(--text)" }}>
      <b style={{ fontFamily: "var(--font-sans)" }}>{hover === 0 ? "Hiện tại (T)" : `Sau ${hover} phiên (T+${hover})`}</b>
      {hover > 0 && <><br/><span style={{ color: "var(--info)" }}>P95</span> {vnd(h.p95)}<br/><span style={{ color: "var(--accent)" }}>P50</span> {vnd(h.p50)}<br/><span style={{ color: "var(--info)" }}>P5</span>&nbsp; {vnd(h.p5)}</>}
      {hover === 0 && <><br/>{vnd(lastClose)}</>}
      {band && <><br/><span style={{ color: "var(--model)" }}>Conformal</span> {vnd(band.lower)} – {vnd(band.upper)}</>}
    </div>}
  </div>;
}
