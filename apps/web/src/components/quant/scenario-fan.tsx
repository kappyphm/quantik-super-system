"use client";

import { useT } from "@/lib/i18n";
import { formatPrice, formatSignedPct } from "./format";

const W = 640;
const H = 200;
const PAD_L = 8;
const PAD_R = 8;
const PAD_Y = 18;
const STEPS = 10;

/**
 * Fan of simulated outcomes over the next sessions: the shaded cone holds 90% of
 * simulated paths (5th–95th percentile), the middle line is the median.
 */
export function ScenarioFan({
  price,
  low,
  mid,
  high,
  horizon,
}: {
  price: number;
  low: number;
  mid: number;
  high: number;
  horizon: number;
}) {
  const t = useT();
  const yMin = Math.min(low, 0) * 1.12;
  const yMax = Math.max(high, 0) * 1.12;
  const x = (step: number) => PAD_L + (step / STEPS) * (W - PAD_L - PAD_R);
  const y = (ret: number) => PAD_Y + ((yMax - ret) / (yMax - yMin || 1)) * (H - PAD_Y * 2);
  // Spread widens with the square root of time, as for a random walk.
  const at = (end: number, step: number) => end * Math.sqrt(step / STEPS);
  const line = (end: number, curved: boolean) =>
    Array.from({ length: STEPS + 1 }, (_, step) =>
      `${step === 0 ? "M" : "L"}${x(step).toFixed(1)},${y(curved ? at(end, step) : (end * step) / STEPS).toFixed(1)}`,
    ).join(" ");
  const cone =
    Array.from({ length: STEPS + 1 }, (_, step) => `${x(step).toFixed(1)},${y(at(high, step)).toFixed(1)}`).join(" ") +
    " " +
    Array.from({ length: STEPS + 1 }, (_, i) => {
      const step = STEPS - i;
      return `${x(step).toFixed(1)},${y(at(low, step)).toFixed(1)}`;
    }).join(" ");

  const outcomes = [
    { key: "high", label: t("kich_ban_thuan_loi"), ret: high, tone: "positive" },
    { key: "mid", label: t("kich_ban_trung_vi"), ret: mid, tone: "neutral" },
    { key: "low", label: t("kich_ban_bat_loi"), ret: low, tone: "negative" },
  ] as const;

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_260px] lg:items-center">
      <figure className="m-0">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-auto w-full"
        role="img"
        aria-label={t("quat_kich_ban_aria", { horizon })}
      >
        <line x1={PAD_L} x2={W - PAD_R} y1={y(0)} y2={y(0)} stroke="var(--border)" strokeDasharray="4 5" />
        <polygon points={cone} fill="color-mix(in srgb, var(--accent) 14%, transparent)" className="motion-fade" />
        <path d={line(high, true)} fill="none" stroke="var(--positive)" strokeWidth={2} pathLength={1} className="q-draw" />
        <path d={line(low, true)} fill="none" stroke="var(--negative)" strokeWidth={2} pathLength={1} className="q-draw" />
        <path
          d={line(mid, false)}
          fill="none"
          stroke="var(--text)"
          strokeWidth={2}
          strokeDasharray="1"
          pathLength={1}
          className="q-draw"
        />
        <circle cx={x(0)} cy={y(0)} r={5} fill="var(--accent)" />
      </svg>
      <figcaption className="mt-1 flex justify-between text-xs text-[var(--muted)]">
        <span>{t("hom_nay")}</span>
        <span>{t("sau_n_phien", { n: horizon })}</span>
      </figcaption>
      </figure>
      <ul className="motion-stagger grid gap-2.5">
        {outcomes.map((item) => (
          <li
            key={item.key}
            className="flex items-center justify-between gap-3 rounded border border-[var(--border)] bg-[var(--background)] px-3.5 py-2.5"
          >
            <span className="flex items-center gap-2 text-sm">
              <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full" style={{ background: `var(--${item.tone})` }} />
              {item.label}
            </span>
            <span className="text-right">
              <span className="block font-mono text-sm font-medium">{formatPrice(price * (1 + item.ret))}</span>
              <span className="block font-mono text-xs" style={{ color: `var(--${item.tone})` }}>
                {formatSignedPct(item.ret)}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
