"use client";
import { ChevronRight } from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import s from "./kit.module.css";

export type Tone = "positive" | "negative" | "warn" | "info" | "model" | "accent" | "cyan" | "neutral";
type Icon = ComponentType<{ size?: number; "aria-hidden"?: boolean | "true" }>;
const cx = (...v: (string | false | undefined)[]) => v.filter(Boolean).join(" ");

export const kit = s;
export const num = s.num;

/** Màu theo dải điểm 0-100. */
export const bandTone = (v: number | null | undefined): Tone => (v == null ? "neutral" : v >= 65 ? "positive" : v >= 45 ? "warn" : "negative");
/** Tăng xanh, giảm đỏ. */
export const signTone = (v: number | null | undefined): Tone => (v == null || v === 0 ? "neutral" : v > 0 ? "positive" : "negative");

export function Badge({ tone = "neutral", size, icon: Icon, children, title }: { tone?: Tone; size?: "lg"; icon?: Icon; children: ReactNode; title?: string }) {
  return <span className={s.badge} data-tone={tone} data-size={size} title={title}>{Icon && <Icon size={size === "lg" ? 18 : 13} aria-hidden="true"/>}{children}</span>;
}
export function Tip({ text, children, low }: { text: ReactNode; children: ReactNode; low?: boolean }) {
  return <span className={cx(s.tip, low && s.tipLow)} tabIndex={0}>{children}<span className={s.tipBody} role="tooltip">{text}</span></span>;
}
export function Card({ title, icon: Icon, action, tone, children, id, className, hover }: { title?: ReactNode; icon?: Icon; action?: ReactNode; tone?: Tone; children: ReactNode; id?: string; className?: string; hover?: boolean }) {
  return <section id={id} className={cx(s.card, className)} data-tone={tone} data-hover={hover}>
    {title && <div className={s.cardHead}><h2 className={s.cardTitle}>{Icon && <Icon size={18} aria-hidden="true"/>}{title}</h2>{action}</div>}
    <div className={s.cardBody}>{children}</div></section>;
}
export function StatCard({ label, value, unit, delta, deltaTone, hint, icon: Icon, tone, accent, children }: { label: ReactNode; value: ReactNode; unit?: string; delta?: ReactNode; deltaTone?: Tone; hint?: ReactNode; icon?: Icon; tone?: Tone; accent?: boolean; children?: ReactNode }) {
  return <div className={s.stat} data-tone={tone}>
    <div className={s.statLabel}>{Icon && <Icon size={16} aria-hidden="true"/>}{label}</div>
    <div className={s.statValue} data-accent={accent}>{value}{unit && <small>{unit}</small>}</div>
    {delta != null && <div className={s.delta} data-tone={deltaTone ?? "neutral"}>{delta}</div>}
    {hint && <div className={s.statHint}>{hint}</div>}{children}</div>;
}
export function Meter({ value, max = 100, tone, label, valueText, size }: { value: number | null | undefined; max?: number; tone?: Tone; label?: ReactNode; valueText?: ReactNode; size?: "sm" }) {
  const pct = value == null ? 0 : Math.max(0, Math.min(1, value / max));
  return <div className={s.meter} data-tone={tone ?? bandTone(value == null ? null : (value / max) * 100)} data-size={size}>
    {(label || valueText) && <div className={s.meterTop}><span>{label}</span><span className={s.num}>{valueText}</span></div>}
    <div className={s.meterTrack} role="meter" aria-valuenow={value ?? undefined} aria-valuemin={0} aria-valuemax={max} aria-label={typeof label === "string" ? label : undefined}><i style={{ width: `${pct * 100}%` }}/></div></div>;
}
const toneVar: Record<Tone, string> = { positive: "var(--positive)", negative: "var(--negative)", warn: "var(--neutral)", info: "var(--info)", model: "var(--model)", accent: "var(--accent)", cyan: "var(--cyan)", neutral: "var(--muted)" };
export function ScoreRing({ value, size = 140, caption }: { value: number | null | undefined; size?: number; caption?: string }) {
  const r = (size - 14) / 2, c = 2 * Math.PI * r, pct = value == null ? 0 : Math.max(0, Math.min(100, value)) / 100;
  const color = toneVar[bandTone(value)];
  const gid = `ring-${size}-${Math.round(value ?? 0)}`;
  return <div className={s.ring} style={{ width: size, height: size, ["--ringc" as string]: color }} role="img" aria-label={`Điểm ${value == null ? "chưa có" : Math.round(value)} trên 100`}>
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}><defs><linearGradient id={gid} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={color} stopOpacity=".55"/><stop offset="1" stopColor={color}/></linearGradient></defs><circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--overlay)" strokeWidth="10"/>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={`url(#${gid})`} strokeWidth="10" strokeLinecap="round" strokeDasharray={`${c * pct} ${c}`}/></svg>
    <div className={s.ringText}><strong>{value == null ? "—" : Math.round(value)}</strong><span>{caption ?? "/100"}</span></div></div>;
}
export function Segmented<T extends string>({ options, value, onChange, label }: { options: { value: T; label: string }[]; value: T; onChange: (v: T) => void; label: string }) {
  return <div className={s.seg} role="group" aria-label={label}>{options.map(o => <button key={o.value} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}>{o.label}</button>)}</div>;
}
export function Collapsible({ title, children, open }: { title: ReactNode; children: ReactNode; open?: boolean }) {
  return <details className={s.coll} open={open}><summary><ChevronRight size={16} aria-hidden="true"/>{title}</summary><div className={s.collBody}>{children}</div></details>;
}
export function Notice({ tone = "info", icon: Icon, children, role }: { tone?: "info" | "warn" | "negative" | "positive" | "model"; icon?: Icon; children: ReactNode; role?: string }) {
  return <div className={s.notice} data-tone={tone} role={role}>{Icon && <Icon size={18} aria-hidden="true"/>}<div>{children}</div></div>;
}
export function Metric({ label, children, note }: { label: ReactNode; children: ReactNode; note?: ReactNode }) {
  return <div className={s.metric}><dt>{label}</dt><dd>{children}</dd>{note && <small>{note}</small>}</div>;
}
export const Metrics = ({ children }: { children: ReactNode }) => <dl className={s.metrics}>{children}</dl>;
export function TableWrap({ children, label }: { children: ReactNode; label: string }) {
  return <div className={s.tableWrap} tabIndex={0} role="region" aria-label={`${label}; cuộn ngang để xem`}>{children}</div>;
}
export function Arrow({ value, digits = 2 }: { value: number | null | undefined; digits?: number }) {
  if (value == null) return <span className={s.muted}>—</span>;
  const t = signTone(value), txt = `${value > 0 ? "+" : ""}${(value * 100).toFixed(digits).replace(".", ",")}%`;
  return <span className={s[t === "positive" ? "positive" : t === "negative" ? "negative" : "muted"]} style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{value > 0 ? "▲" : value < 0 ? "▼" : "–"} {txt}</span>;
}
