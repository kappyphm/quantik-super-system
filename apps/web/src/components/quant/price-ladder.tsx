"use client";

import { useT } from "@/lib/i18n";
import { formatPrice, formatSignedPct } from "./format";

export type LadderLevel = {
  key: string;
  label: string;
  price: number;
  tone: "positive" | "negative" | "neutral" | "accent" | "muted";
};

/**
 * Horizontal price ladder: every level is placed on one scale so the distance between
 * stop loss, current price and target reads at a glance.
 */
export function PriceLadder({ levels, reference }: { levels: LadderLevel[]; reference: number }) {
  const t = useT();
  const prices = levels.map((level) => level.price);
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const pad = (high - low) * 0.08 || reference * 0.02;
  const min = low - pad;
  const max = high + pad;
  const pos = (price: number) => ((price - min) / (max - min)) * 100;
  const sorted = [...levels].sort((a, b) => a.price - b.price);
  const stop = levels.find((level) => level.key === "stop");
  const target = levels.find((level) => level.key === "target");
  const refPos = pos(reference);

  return (
    <div>
      <div className="relative mx-2 mt-10 mb-12 h-3" aria-hidden="true">
        <div className="absolute inset-0 rounded-full bg-[var(--raised)]" />
        {stop ? (
          <div
            className="q-grow-left absolute inset-y-0 rounded-l-full bg-[color-mix(in_srgb,var(--negative)_45%,transparent)]"
            style={{ left: `${pos(stop.price)}%`, width: `${refPos - pos(stop.price)}%` }}
          />
        ) : null}
        {target ? (
          <div
            className="q-grow-right absolute inset-y-0 rounded-r-full bg-[color-mix(in_srgb,var(--positive)_45%,transparent)]"
            style={{ left: `${refPos}%`, width: `${pos(target.price) - refPos}%` }}
          />
        ) : null}
        {sorted.map((level, index) => {
          const above = index % 2 === 0;
          return (
            <div
              key={level.key}
              className="motion-fade absolute top-1/2"
              style={{ left: `${pos(level.price)}%`, animationDelay: `${120 + index * 70}ms` }}
            >
              <span
                className="absolute top-1/2 left-0 block h-5 w-[3px] -translate-x-1/2 -translate-y-1/2 rounded-full"
                style={{ background: `var(--${level.tone === "muted" ? "border" : level.tone})` }}
              />
              <span
                className={`absolute left-0 -translate-x-1/2 text-center whitespace-nowrap ${
                  above ? "bottom-4" : "top-4"
                }`}
              >
                <span className="block text-[11px] text-[var(--muted)]">{level.label}</span>
                <span className="block font-mono text-xs font-medium">{formatPrice(level.price)}</span>
              </span>
            </div>
          );
        })}
      </div>
      <ul className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-3" aria-label={t("vung_gia_can_theo_doi")}>
        {[...sorted].reverse().map((level) => (
          <li key={level.key} className="flex items-center justify-between gap-3 border-b border-[var(--border)] py-1.5">
            <span className="flex items-center gap-2 text-[var(--muted)]">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full"
                style={{ background: `var(--${level.tone === "muted" ? "border" : level.tone})` }}
              />
              {level.label}
            </span>
            <span className="font-mono">
              {formatPrice(level.price)}
              {level.key !== "current" ? (
                <span className="ml-2 text-xs text-[var(--muted)]">
                  {formatSignedPct(level.price / reference - 1)}
                </span>
              ) : null}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
