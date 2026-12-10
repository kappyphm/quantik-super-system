import type { DictionaryKey, Translate } from "@/lib/i18n";
import { formatNumber, formatSignedPct } from "@/components/quant/format";

const ASSESSMENTS: Record<string, { key: DictionaryKey; tone: "positive" | "neutral" | "negative" }> = {
  STRONG: { key: "assess_strong", tone: "positive" },
  LEAN_STRONG: { key: "assess_lean_strong", tone: "positive" },
  ACCUMULATION: { key: "assess_accumulation", tone: "neutral" },
  LEAN_ACCUM: { key: "assess_lean_accum", tone: "neutral" },
  NEUTRAL: { key: "assess_neutral", tone: "neutral" },
  DISTRIBUTION: { key: "assess_distribution", tone: "negative" },
};

const RUN_STATUSES: Record<string, DictionaryKey> = {
  PUBLISHED: "run_published",
  WAITING_DATA: "run_waiting_data",
  RUNNING: "run_running",
  FAILED: "run_failed",
};

const REJECTIONS: Record<string, DictionaryKey> = {
  INVALID_OR_MISSING_BARS: "reject_bad_data",
  UNADJUSTED_OR_BAD_BAR: "reject_bad_bar",
  INSUFFICIENT_HISTORY: "reject_short_history",
  SCREENING_INSUFFICIENT_HISTORY: "reject_short_history",
  INPUT_UNAVAILABLE: "reject_input_unavailable",
  NO_COMPARISON_SESSIONS: "reject_no_comparison",
  SCREENING_LOW_LIQUIDITY: "reject_low_liquidity",
};

export function assessment(code: string, t: Translate) {
  const entry = ASSESSMENTS[code];
  return entry ? { label: t(entry.key), tone: entry.tone } : { label: code, tone: "neutral" as const };
}

export function runStatus(code: string, t: Translate): string {
  const key = RUN_STATUSES[code];
  return key ? t(key) : code;
}

export function rejectionText(reasons: unknown[] | null | undefined, t: Translate): string {
  if (!reasons || reasons.length === 0) return "";
  const texts = reasons.map((reason) => {
    const key = REJECTIONS[String(reason)];
    return key ? t(key) : String(reason);
  });
  return [...new Set(texts)].join(" · ");
}

function value(record: Record<string, unknown> | null | undefined, key: string): number | null {
  const raw = record?.[key];
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}

export function priceOf(row: { price_summary: Record<string, unknown> }) {
  return {
    close: value(row.price_summary, "close"),
    change1d: value(row.price_summary, "pct_change_1d"),
    change20d: value(row.price_summary, "pct_change_20d"),
  };
}

export function volumeRatio(row: { volume_context: Record<string, unknown> }): number | null {
  return value(row.volume_context, "vol_ratio_20");
}

/** Labelled, formatted price and volume facts for the detail panel. */
export function detailFacts(
  row: { price_summary: Record<string, unknown>; volume_context: Record<string, unknown> },
  t: Translate,
): { label: string; text: string }[] {
  const p = row.price_summary;
  const v = row.volume_context;
  const price = (key: string) => formatNumber(value(p, key), 2);
  const pct = (key: string) => formatSignedPct(value(p, key));
  const ratio = value(v, "vol_ratio_20");
  return [
    { label: t("gia_dong_cua"), text: price("close") },
    { label: t("thay_doi_1_phien"), text: pct("pct_change_1d") },
    { label: t("thay_doi_10_phien"), text: pct("pct_change_10d") },
    { label: t("thay_doi_20_phien"), text: pct("pct_change_20d") },
    { label: "MA20", text: price("ma20") },
    { label: "MA50", text: price("ma50") },
    { label: t("cao_nhat_20_phien"), text: price("high20") },
    { label: t("thap_nhat_20_phien"), text: price("low20") },
    { label: t("cao_nhat_52_tuan"), text: price("high52") },
    {
      label: t("so_voi_dinh_20_phien"),
      text: value(p, "pct_of_high20") == null ? "-" : formatSignedPct((value(p, "pct_of_high20") as number) - 1),
    },
    { label: t("kl_tb_5_phien"), text: formatNumber(value(v, "vol_avg5"), 0) },
    { label: t("kl_tb_20_phien"), text: formatNumber(value(v, "vol_avg20"), 0) },
    { label: t("kl_phien_so_tb20"), text: ratio == null ? "-" : `×${formatNumber(ratio, 2)}` },
  ];
}
