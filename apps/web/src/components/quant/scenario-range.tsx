"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { useT } from "@/lib/i18n";
import { formatPrice, formatSignedPct } from "./format";

type Key = "low" | "mid" | "high";

/**
 * Where simulated prices end after `horizon` sessions: the bar spans the 5th–95th
 * percentile of end-of-period returns, with the median marked. Only end-of-period
 * percentiles are drawn; no per-session path is implied.
 */
export function ScenarioRange({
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
  const [active, setActive] = useState<Key>("mid");
  const refs = useRef<Record<Key, HTMLButtonElement | null>>({ low: null, mid: null, high: null });
  const items: { key: Key; label: string; ret: number; tone: string }[] = [
    { key: "low", label: t("kich_ban_bat_loi"), ret: low, tone: "negative" },
    { key: "mid", label: t("kich_ban_trung_vi"), ret: mid, tone: "neutral" },
    { key: "high", label: t("kich_ban_thuan_loi"), ret: high, tone: "positive" },
  ];
  const extent = Math.max(Math.abs(low), Math.abs(high), 0.02) * 1.15;
  const pos = (ret: number) => ((ret + extent) / (2 * extent)) * 100;
  const current = items.find((item) => item.key === active) ?? items[1];

  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    const order: Key[] = ["low", "mid", "high"];
    const index = order.indexOf(active);
    let next = index;
    if (event.key === "ArrowRight" || event.key === "ArrowUp") next = Math.min(2, index + 1);
    else if (event.key === "ArrowLeft" || event.key === "ArrowDown") next = Math.max(0, index - 1);
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = 2;
    else return;
    event.preventDefault();
    setActive(order[next]);
    refs.current[order[next]]?.focus();
  }

  return (
    <div className="grid gap-5">
      <div className="rounded border border-[var(--border)] bg-[var(--background)] p-4" aria-live="polite">
        <p className="text-sm text-[var(--muted)]">
          {current.label} · {t("sau_n_phien", { n: horizon })}
        </p>
        <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
          <span className="font-mono text-[26px] font-semibold">{formatPrice(price * (1 + current.ret))}</span>
          <span className="font-mono text-base" style={{ color: `var(--${current.tone})` }}>
            {formatSignedPct(current.ret)}
          </span>
        </p>
        <p className="mt-1 text-xs text-[var(--muted)]">{t("tu_gia_tham_chieu", { price: formatPrice(price) })}</p>
      </div>

      <div className="relative mx-3 h-12" aria-hidden="true">
        <div className="absolute top-5 right-0 left-0 h-2 rounded-full bg-[var(--raised)]" />
        <div
          className="q-range-band absolute top-5 h-2 rounded-full"
          style={{
            left: `${pos(low)}%`,
            width: `${pos(high) - pos(low)}%`,
            background: "linear-gradient(90deg, var(--negative), var(--neutral) 50%, var(--positive))",
            opacity: 0.55,
          }}
        />
        <span className="absolute top-3 h-6 w-px bg-[var(--muted)]" style={{ left: `${pos(0)}%` }} />
        <span className="absolute top-10 -translate-x-1/2 text-[11px] text-[var(--muted)]" style={{ left: `${pos(0)}%` }}>
          {t("gia_hien_tai")}
        </span>
        {items.map((item) => (
          <span
            key={item.key}
            className="absolute top-6 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[var(--surface)] transition-transform duration-150"
            style={{
              left: `${pos(item.ret)}%`,
              background: `var(--${item.tone})`,
              transform: `translate(-50%, -50%) scale(${item.key === active ? 1.35 : 1})`,
            }}
          />
        ))}
      </div>

      <div role="radiogroup" aria-label={t("chon_kich_ban")} onKeyDown={onKey} className="grid grid-cols-3 gap-2">
        {items.map((item) => {
          const selected = item.key === active;
          return (
            <button
              key={item.key}
              ref={(el) => {
                refs.current[item.key] = el;
              }}
              type="button"
              role="radio"
              aria-checked={selected}
              tabIndex={selected ? 0 : -1}
              onClick={() => setActive(item.key)}
              className={`rounded border px-2.5 py-2 text-left transition-colors duration-150 ${
                selected ? "border-[var(--accent)] bg-[color-mix(in_srgb,var(--accent)_10%,transparent)]" : "border-[var(--border)]"
              }`}
            >
              <span className="flex items-center gap-1.5 text-xs text-[var(--muted)]">
                <span aria-hidden="true" className="h-2 w-2 rounded-full" style={{ background: `var(--${item.tone})` }} />
                {item.label}
              </span>
              <span className="mt-1 block font-mono text-sm">{formatPrice(price * (1 + item.ret))}</span>
              <span className="block font-mono text-xs" style={{ color: `var(--${item.tone})` }}>
                {formatSignedPct(item.ret)}
              </span>
            </button>
          );
        })}
      </div>
      <p className="text-xs leading-[1.6] text-[var(--muted)]">{t("kich_ban_cuoi_ky_note", { n: horizon })}</p>
    </div>
  );
}
