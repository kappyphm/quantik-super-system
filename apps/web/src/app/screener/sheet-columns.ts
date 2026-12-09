import type { ScreeningRow } from "@/lib/api";
import type { DictionaryKey, Translate } from "@/lib/i18n";
import { formatNumber, formatPct, formatSignedPct } from "@/components/quant/format";
import { assessment } from "./labels";

export type SheetGroup = "overview" | "signals" | "price" | "liquidity";

export const SHEET_GROUPS: { id: SheetGroup; label: DictionaryKey }[] = [
  { id: "overview", label: "sheet_group_overview" },
  { id: "signals", label: "sheet_group_signals" },
  { id: "price", label: "sheet_group_price" },
  { id: "liquidity", label: "sheet_group_liquidity" },
];

export type Tone = "positive" | "neutral" | "negative" | "muted" | undefined;
export type CellValue = { text: string; tone?: Tone; chip?: boolean; bar?: number };

export type SheetColumn = {
  key: string;
  group: SheetGroup;
  label: DictionaryKey;
  hint: DictionaryKey;
  align?: "right";
  wide?: boolean;
  value: (row: ScreeningRow, t: Translate) => CellValue;
};

function num(record: Record<string, unknown> | null | undefined, key: string): number | null {
  const raw = record?.[key];
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}

function signed(value: number | null): CellValue {
  return {
    text: formatSignedPct(value),
    tone: value == null || value === 0 ? undefined : value > 0 ? "positive" : "negative",
  };
}

function groupScore(row: ScreeningRow, group: string, warn = false): CellValue {
  const data = row.groups?.[group] as Record<string, unknown> | undefined;
  const score = num(data, "score");
  const met = num(data, "true_count");
  if (score == null) return { text: "-", tone: "muted" };
  const tone: Tone = warn ? (score >= 57 ? "negative" : undefined) : score >= 57 ? "positive" : undefined;
  return { text: `${formatNumber(score, 0)} · ${met ?? "-"}/7`, tone };
}

/** Fifteen main columns of the screening sheet, all taken from the published scan. */
export const SHEET_COLUMNS: SheetColumn[] = [
  {
    key: "assessment",
    group: "overview",
    label: "danh_gia_2",
    hint: "sheet_hint_assessment",
    value: (row, t) => {
      const tag = assessment(row.assessment, t);
      return { text: tag.label, tone: tag.tone, chip: true };
    },
  },
  {
    key: "score",
    group: "overview",
    label: "diem_tong_2",
    hint: "sheet_hint_score",
    value: (row) => ({ text: formatNumber(row.overall_score, 0), bar: row.overall_score }),
  },
  { key: "strong", group: "signals", label: "assess_strong", hint: "sheet_hint_strong", value: (row) => groupScore(row, "strong") },
  {
    key: "accumulation",
    group: "signals",
    label: "assess_accumulation",
    hint: "sheet_hint_accumulation",
    value: (row) => groupScore(row, "accumulation"),
  },
  {
    key: "distribution",
    group: "signals",
    label: "assess_distribution",
    hint: "sheet_hint_distribution",
    value: (row) => groupScore(row, "distribution", true),
  },
  {
    key: "close",
    group: "price",
    label: "gia_dong_cua",
    hint: "sheet_hint_close",
    align: "right",
    value: (row) => ({ text: formatNumber(num(row.price_summary, "close"), 2) }),
  },
  {
    key: "change1d",
    group: "price",
    label: "thay_doi_1_phien",
    hint: "sheet_hint_change1d",
    align: "right",
    value: (row) => signed(num(row.price_summary, "pct_change_1d")),
  },
  {
    key: "change20d",
    group: "price",
    label: "thay_doi_20_phien",
    hint: "sheet_hint_change20d",
    align: "right",
    value: (row) => signed(num(row.price_summary, "pct_change_20d")),
  },
  {
    key: "vs_ma20",
    group: "price",
    label: "sheet_vs_ma20",
    hint: "sheet_hint_vs_ma20",
    align: "right",
    value: (row) => {
      const close = num(row.price_summary, "close");
      const ma = num(row.price_summary, "ma20");
      return signed(close != null && ma ? close / ma - 1 : null);
    },
  },
  {
    key: "vs_high20",
    group: "price",
    label: "so_voi_dinh_20_phien",
    hint: "sheet_hint_vs_high20",
    align: "right",
    value: (row) => {
      const ratio = num(row.price_summary, "pct_of_high20");
      return signed(ratio == null ? null : ratio - 1);
    },
  },
  {
    key: "vs_high52",
    group: "price",
    label: "sheet_vs_high52",
    hint: "sheet_hint_vs_high52",
    align: "right",
    value: (row) => {
      const close = num(row.price_summary, "close");
      const high = num(row.price_summary, "high52");
      return signed(close != null && high ? close / high - 1 : null);
    },
  },
  {
    key: "range20",
    group: "price",
    label: "sheet_range20",
    hint: "sheet_hint_range20",
    align: "right",
    value: (row) => {
      const high = num(row.price_summary, "high20");
      const low = num(row.price_summary, "low20");
      return { text: high != null && low ? formatPct(high / low - 1) : "-" };
    },
  },
  {
    key: "vol_ratio",
    group: "liquidity",
    label: "kl_so_tb20",
    hint: "sheet_hint_vol_ratio",
    align: "right",
    value: (row) => {
      const ratio = num(row.volume_context, "vol_ratio_20");
      return { text: ratio == null ? "-" : `×${formatNumber(ratio, 2)}`, tone: ratio != null && ratio >= 1.5 ? "positive" : undefined };
    },
  },
  {
    key: "vol_avg20",
    group: "liquidity",
    label: "kl_tb_20_phien",
    hint: "sheet_hint_vol_avg20",
    align: "right",
    value: (row) => ({ text: formatNumber(num(row.volume_context, "vol_avg20"), 0) }),
  },
];

/** The symbol column is fixed on the left, so the sheet shows 15 columns in all. */
export const SHEET_COLUMN_COUNT = SHEET_COLUMNS.length + 1;
