"use client";

import type { ReactNode } from "react";
import { formatVnd } from "@/lib/format";
import { useT, type DictionaryKey, type Translate } from "@/lib/i18n";
import { formatNumber, formatPct, formatPrice, formatSignedPct } from "./format";
import { TermHint } from "./term-hint";

export type Tone = "positive" | "neutral" | "negative";
export type Obj = Record<string, unknown>;

export const ENUMS: Record<string, DictionaryKey> = {
  BULL: "regime_bull",
  BEAR: "regime_bear",
  SIDEWAY: "regime_sideway",
  CRISIS: "regime_crisis",
  UNKNOWN: "regime_unknown",
  NEUTRAL: "qm_regime_neutral",
  WEAK: "qm_regime_weak",
  UP: "qm_dir_up",
  DOWN: "qm_dir_down",
  FLAT: "qm_dir_flat",
  PERSISTENT: "qm_hurst_persistent",
  MEAN_REVERTING: "qm_hurst_mean_reverting",
  RANDOM: "qm_hurst_random",
  READY: "qm_timing_ready",
  WATCH: "qm_timing_watch",
  BLOCKED: "qm_timing_blocked",
  PASS: "qm_dq_pass",
  FAIL: "qm_dq_fail",
  "garch-filtered-bootstrap": "qm_innov_garch",
  "iid-bootstrap": "qm_innov_iid",
};

export type Format = "pct" | "pct2" | "spct" | "spct2" | "spct3" | "num" | "num1" | "num3" | "int" | "price" | "vnd" | "bool" | "enum" | "dir" | "bps" | "pctRaw" | "exp" | "text";

export type Field = { key: string; label: DictionaryKey; hint?: DictionaryKey; format: Format };

export function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function obj(value: unknown): Obj {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Obj) : {};
}

export function formatValue(value: unknown, format: Format, t: Translate): string | null {
  if (value === undefined || value === null) return null;
  if (format === "bool") return typeof value === "boolean" ? (value ? t("co") : t("khong")) : null;
  if (format === "enum") {
    const key = typeof value === "string" ? ENUMS[value] : undefined;
    return key ? t(key) : null;
  }
  if (format === "text") return typeof value === "string" || typeof value === "number" ? String(value) : null;
  const n = num(value);
  if (n == null) return null;
  switch (format) {
    case "pct":
      return formatPct(n, 1);
    case "pct2":
      return formatPct(n, 2);
    case "spct":
      return formatSignedPct(n, 1);
    case "spct2":
      return formatSignedPct(n, 2);
    case "spct3":
      return formatSignedPct(n, 3);
    case "num":
      return formatNumber(n, 2);
    case "num1":
      return formatNumber(n, 1);
    case "num3":
      return formatNumber(n, 3);
    case "int":
      return formatPrice(n);
    case "price":
      return formatPrice(n);
    case "vnd":
      return formatVnd(Math.round(n));
    case "bps":
      return formatPct(n / 10000, 2);
    case "pctRaw":
      return `${formatNumber(n, 1)}%`;
    case "exp":
      return n.toExponential(2);
    case "dir":
      return n > 0 ? t("qm_dir_up") : n < 0 ? t("qm_dir_down") : t("qm_dir_flat");
  }
  return null;
}

export function FieldGrid({ source, fields }: { source: Obj; fields: Field[] }) {
  const t = useT();
  return (
    <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-2 xl:grid-cols-3">
      {fields.map((field) => {
        const text = formatValue(source[field.key], field.format, t);
        return (
          <div key={field.key} className="flex items-center justify-between gap-3 border-b border-[var(--border)] py-2 text-sm">
            <dt className="flex items-center gap-1 text-[var(--muted)]">
              {t(field.label)}
              {field.hint ? <TermHint label={t(field.label)}>{t(field.hint)}</TermHint> : null}
            </dt>
            <dd className={`font-mono ${text == null ? "text-[var(--muted)]" : ""}`}>{text ?? t("qm_missing")}</dd>
          </div>
        );
      })}
    </dl>
  );
}

export function Reading({ tone, children }: { tone: Tone; children: ReactNode }) {
  const t = useT();
  return (
    <p
      className="rounded border border-[var(--border)] bg-[var(--background)] p-3 text-sm leading-[1.7]"
      style={{ borderLeft: `3px solid var(--${tone})` }}
    >
      <b className="mr-1 font-semibold">{t("qm_reading")}:</b>
      {children}
    </p>
  );
}

