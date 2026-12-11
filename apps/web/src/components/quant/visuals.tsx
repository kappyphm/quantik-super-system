"use client";

import { useEffect, useState } from "react";

/** True one frame after mount, so CSS transitions run from their start state. */
export function useEntered(): boolean {
  const [entered, setEntered] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setEntered(true));
    return () => cancelAnimationFrame(id);
  }, []);
  return entered;
}

type Tone = "positive" | "neutral" | "negative" | "accent" | "muted";

function clampRatio(value: number, min: number, max: number) {
  if (max === min) return 0;
  return Math.max(0, Math.min(1, (value - min) / (max - min)));
}

/** Horizontal scale with zones, threshold ticks and an animated marker. */
export function Gauge({
  value,
  min,
  max,
  marks = [],
  leftLabel,
  rightLabel,
  tone = "accent",
}: {
  value: number;
  min: number;
  max: number;
  marks?: { at: number; label: string }[];
  leftLabel?: string;
  rightLabel?: string;
  tone?: Tone;
}) {
  const entered = useEntered();
  const ratio = clampRatio(value, min, max);
  const origin = min < 0 && max > 0 ? clampRatio(0, min, max) : 0;
  const start = Math.min(origin, ratio);
  const width = Math.abs(ratio - origin);
  return (
    <div className="pt-6 pb-1">
      <div className="relative h-2 rounded-full bg-[var(--raised)]">
        <div
          className="absolute top-0 h-2 rounded-full transition-all duration-700 ease-out"
          style={{
            left: `${(entered ? start : origin) * 100}%`,
            width: `${(entered ? width : 0) * 100}%`,
            background: `var(--${tone})`,
            opacity: 0.55,
          }}
        />
        {marks.map((mark) => (
          <span
            key={mark.label + mark.at}
            className="absolute -top-1 h-4 w-px bg-[var(--muted)]"
            style={{ left: `${clampRatio(mark.at, min, max) * 100}%` }}
          >
            <span className="absolute -top-5 left-1/2 -translate-x-1/2 text-[11px] whitespace-nowrap text-[var(--muted)]">
              {mark.label}
            </span>
          </span>
        ))}
        <span
          className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[var(--surface)] shadow transition-[left] duration-700 ease-out"
          style={{ left: `${(entered ? ratio : origin) * 100}%`, background: `var(--${tone})` }}
        />
      </div>
      {leftLabel || rightLabel ? (
        <div className="mt-2 flex justify-between text-xs text-[var(--muted)]">
          <span>{leftLabel}</span>
          <span>{rightLabel}</span>
        </div>
      ) : null}
    </div>
  );
}

export type BarRow = { key: string; label: string; value: number; text: string; tone?: Tone; note?: string };

/** Rows of horizontal bars that grow in one after another. */
export function BarList({ rows, max, min = 0 }: { rows: BarRow[]; max: number; min?: number }) {
  const entered = useEntered();
  const origin = min < 0 ? clampRatio(0, min, max) : 0;
  return (
    <ul className="grid gap-2.5">
      {rows.map((row, index) => {
        const ratio = clampRatio(row.value, min, max);
        const left = Math.min(origin, ratio);
        const width = Math.abs(ratio - origin);
        return (
          <li key={row.key} className="grid grid-cols-[minmax(96px,34%)_1fr_auto] items-center gap-3 text-sm">
            <span className="truncate text-[var(--muted)]" title={row.label}>
              {row.label}
              {row.note ? <span className="ml-1 text-xs">{row.note}</span> : null}
            </span>
            <span className="relative h-2.5 rounded-full bg-[var(--raised)]">
              {min < 0 ? (
                <span className="absolute -top-1 h-4.5 w-px bg-[var(--border)]" style={{ left: `${origin * 100}%` }} />
              ) : null}
              <span
                className="absolute top-0 h-2.5 rounded-full transition-all duration-700 ease-out"
                style={{
                  left: `${(entered ? left : origin) * 100}%`,
                  width: `${(entered ? width : 0) * 100}%`,
                  background: `var(--${row.tone ?? "accent"})`,
                  transitionDelay: `${index * 50}ms`,
                }}
              />
            </span>
            <span className="min-w-[64px] text-right font-mono">{row.text}</span>
          </li>
        );
      })}
    </ul>
  );
}

/** Vertical bars around zero with an optional ±band (e.g. autocorrelation lags). */
export function ColumnChart({
  values,
  labels,
  band,
  title,
}: {
  values: number[];
  labels: string[];
  band?: number;
  title: string;
}) {
  const entered = useEntered();
  const extent = Math.max(0.1, band ?? 0, ...values.map((v) => Math.abs(v))) * 1.15;
  const height = 160;
  const mid = height / 2;
  const scale = (v: number) => (v / extent) * mid;
  const step = 400 / values.length;
  return (
    <svg viewBox={`0 0 400 ${height + 22}`} className="h-auto w-full max-h-[240px]" role="img" aria-label={title}>
      {band != null ? (
        <rect x={0} y={mid - scale(band)} width={400} height={scale(band) * 2} fill="var(--raised)" />
      ) : null}
      <line x1={0} x2={400} y1={mid} y2={mid} stroke="var(--border)" strokeWidth={0.4} vectorEffect="non-scaling-stroke" />
      {values.map((value, index) => {
        const h = Math.abs(scale(value));
        const outside = band != null && Math.abs(value) > band;
        return (
          <rect
            key={labels[index]}
            x={index * step + step * 0.2}
            width={step * 0.6}
            y={value >= 0 ? mid - (entered ? h : 0) : mid}
            height={entered ? h : 0}
            fill={outside ? (value > 0 ? "var(--positive)" : "var(--negative)") : "var(--muted)"}
            style={{ transition: `all 600ms cubic-bezier(.2,.8,.2,1) ${index * 40}ms` }}
          >
            <title>{`${labels[index]}: ${value.toFixed(3)}`}</title>
          </rect>
        );
      })}
      {labels.map((label, index) => (
        <text
          key={label}
          x={index * step + step / 2}
          y={height + 14}
          textAnchor="middle"
          fontSize={12}
          fill="var(--muted)"
          className="font-mono"
        >
          {label}
        </text>
      ))}
    </svg>
  );
}

/** One bar split into labelled segments (e.g. cost components). */
export function StackBar({ parts }: { parts: { key: string; label: string; value: number; text: string; tone: Tone }[] }) {
  const entered = useEntered();
  const total = parts.reduce((sum, part) => sum + Math.max(0, part.value), 0) || 1;
  return (
    <div>
      <div className="flex h-3 overflow-hidden rounded-full bg-[var(--raised)]">
        {parts.map((part, index) => (
          <span
            key={part.key}
            className="h-full transition-all duration-700 ease-out"
            style={{
              width: `${entered ? (Math.max(0, part.value) / total) * 100 : 0}%`,
              background: `var(--${part.tone})`,
              opacity: 1 - index * 0.15,
              transitionDelay: `${index * 80}ms`,
            }}
          />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-[var(--muted)]">
        {parts.map((part, index) => (
          <li key={part.key} className="flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ background: `var(--${part.tone})`, opacity: 1 - index * 0.15 }}
            />
            {part.label}: <b className="font-mono font-medium text-[var(--text)]">{part.text}</b>
          </li>
        ))}
      </ul>
    </div>
  );
}
