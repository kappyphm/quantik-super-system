"use client";

import { useState } from "react";
import { formatNumber } from "./format";

export type RadarAxis = { key: string; label: string; hint: string; value: number };

const SIZE = 320;
const CENTER = SIZE / 2;
const RADIUS = 112;

function point(index: number, count: number, ratio: number) {
  const angle = -Math.PI / 2 + (index / count) * Math.PI * 2;
  return [CENTER + Math.cos(angle) * RADIUS * ratio, CENTER + Math.sin(angle) * RADIUS * ratio] as const;
}

/** Seven-axis radar of component scores (0–100); hover or focus an axis to read it. */
export function FactorRadar({ axes, title }: { axes: RadarAxis[]; title: string }) {
  const [active, setActive] = useState<string | null>(null);
  const count = axes.length;
  const shape = axes
    .map((axis, index) => point(index, count, Math.max(0, Math.min(100, axis.value)) / 100).join(","))
    .join(" ");
  const current = axes.find((axis) => axis.key === active) ?? null;

  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,420px)_minmax(0,1fr)] md:items-center">
      <svg viewBox={`-72 -8 ${SIZE + 144} ${SIZE + 16}`} className="mx-auto h-auto w-full max-w-[420px]" role="img" aria-label={title}>
        {[0.25, 0.5, 0.75, 1].map((ring) => (
          <polygon
            key={ring}
            points={axes.map((_, index) => point(index, count, ring).join(",")).join(" ")}
            fill="none"
            stroke="var(--border)"
            strokeWidth={ring === 1 ? 1.2 : 0.8}
          />
        ))}
        {axes.map((axis, index) => {
          const [x, y] = point(index, count, 1);
          return (
            <line
              key={axis.key}
              x1={CENTER}
              y1={CENTER}
              x2={x}
              y2={y}
              stroke={active === axis.key ? "var(--accent)" : "var(--border)"}
              strokeWidth={0.8}
            />
          );
        })}
        <polygon
          points={shape}
          fill="color-mix(in srgb, var(--accent) 22%, transparent)"
          stroke="var(--accent)"
          strokeWidth={2}
          strokeLinejoin="round"
          className="q-radar-shape"
        />
        {axes.map((axis, index) => {
          const [x, y] = point(index, count, Math.max(0, Math.min(100, axis.value)) / 100);
          return (
            <circle
              key={axis.key}
              cx={x}
              cy={y}
              r={active === axis.key ? 5.5 : 3.5}
              fill="var(--accent)"
              className="q-radar-shape"
            />
          );
        })}
        {axes.map((axis, index) => {
          const [x, y] = point(index, count, 1.2);
          const anchor = Math.abs(x - CENTER) < 8 ? "middle" : x > CENTER ? "start" : "end";
          return (
            <text
              key={axis.key}
              x={x}
              y={y}
              textAnchor={anchor}
              dominantBaseline="middle"
              fontSize={11.5}
              fill={active === axis.key ? "var(--accent)" : "var(--muted)"}
            >
              {axis.label}
            </text>
          );
        })}
      </svg>
      <div>
        <ul className="motion-stagger grid gap-1.5">
          {axes.map((axis) => (
            <li key={axis.key}>
              <button
                type="button"
                onMouseEnter={() => setActive(axis.key)}
                onMouseLeave={() => setActive(null)}
                onFocus={() => setActive(axis.key)}
                onBlur={() => setActive(null)}
                aria-describedby={active === axis.key ? `radar-hint-${axis.key}` : undefined}
                className={`grid w-full grid-cols-[minmax(0,1fr)_72px_32px] sm:grid-cols-[minmax(0,1fr)_120px_40px] items-center gap-3 rounded px-2 py-1.5 text-left text-sm ${
                  active === axis.key ? "bg-[var(--raised)]" : ""
                }`}
              >
                <span className="truncate">{axis.label}</span>
                <span className="h-1.5 overflow-hidden rounded-full bg-[var(--raised)]">
                  <span
                    className="q-bar block h-full rounded-full"
                    style={{
                      width: `${Math.max(0, Math.min(100, axis.value))}%`,
                      background: axis.value >= 60 ? "var(--positive)" : axis.value >= 40 ? "var(--neutral)" : "var(--negative)",
                    }}
                  />
                </span>
                <span className="text-right font-mono text-xs">{formatNumber(axis.value, 0)}</span>
              </button>
            </li>
          ))}
        </ul>
        <p
          id={current ? `radar-hint-${current.key}` : undefined}
          aria-live="polite"
          className="mt-3 min-h-[3.2em] text-[13px] leading-[1.6] text-[var(--muted)]"
        >
          {current ? current.hint : null}
        </p>
      </div>
    </div>
  );
}
