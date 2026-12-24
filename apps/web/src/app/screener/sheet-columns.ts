import { floorScore } from "@/design-quant/lib/quant-first-screen";
import type { AnalysisReport, ScreeningRow } from "@/lib/api";
import type { DictionaryKey, Translate } from "@/lib/i18n";
import { formatNumber, formatPct, formatSignedPct } from "@/components/quant/format";

export type SheetGroup = "overview" | "market" | "performance" | "forecast" | "liquidity" | "trade" | "notes";

export const SHEET_GROUPS: { id: SheetGroup; label: DictionaryKey }[] = [
  { id: "overview", label: "sheet_group_overview" },
  { id: "market", label: "sheet_group_market" },
  { id: "performance", label: "sheet_group_performance" },
  { id: "forecast", label: "sheet_group_forecast" },
  { id: "liquidity", label: "sheet_group_liquidity" },
  { id: "trade", label: "sheet_group_trade" },
  { id: "notes", label: "sheet_group_notes" },
];

export type Tone = "positive" | "neutral" | "negative" | "muted" | undefined;
/** A cell value; null means the figure is not available for this stock. */
export type CellValue = { text: string; tone?: Tone; chip?: boolean; bar?: number } | null;

export type SheetContext = { row: ScreeningRow; report: AnalysisReport | null; t: Translate };

export type SheetColumn = {
  key: string;
  group: SheetGroup;
  label: DictionaryKey;
  hint: DictionaryKey;
  align?: "right";
  wide?: boolean;
  /** Filled from the user's own Quant report for the symbol. */
  quant?: boolean;
  value: (context: SheetContext) => CellValue;
};

function num(record: unknown, key: string): number | null {
  const raw = (record as Record<string, unknown> | null | undefined)?.[key];
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}

function signed(value: number | null): CellValue {
  if (value == null) return null;
  return { text: formatSignedPct(value), tone: value === 0 ? undefined : value > 0 ? "positive" : "negative" };
}

function price(value: number | null): CellValue {
  return value == null ? null : { text: formatNumber(value, 0) };
}

const ACTIONS: Record<string, { key: DictionaryKey; tone: Tone }> = {
  BUY_NOW: { key: "action_plan", tone: "positive" },
  WATCH: { key: "action_watch", tone: "neutral" },
  AVOID: { key: "action_avoid", tone: "negative" },
};

const RANKS: Record<string, { key: DictionaryKey; tone: Tone }> = {
  "SWING BUY": { key: "rank_rat_tich_cuc", tone: "positive" },
  "BUY & HOLD": { key: "rank_tich_cuc", tone: "positive" },
  "THEO DÕI": { key: "rank_trung_tinh", tone: "neutral" },
  "YẾU": { key: "rank_yeu", tone: "negative" },
  "TRÁNH": { key: "rank_tieu_cuc", tone: "negative" },
};

const REGIMES: Record<string, { key: DictionaryKey; tone: Tone }> = {
  BULL: { key: "regime_bull", tone: "positive" },
  BEAR: { key: "regime_bear", tone: "negative" },
  SIDEWAY: { key: "regime_sideway", tone: "neutral" },
  CRISIS: { key: "regime_crisis", tone: "negative" },
};

/** Columns the system does not compute yet: they always show as unavailable. */
const notComputed = () => null;

function plan(report: AnalysisReport | null, field: string): CellValue {
  const tradePlan = report?.deep?.trade_plan;
  return tradePlan?.valid ? price(num(tradePlan, field)) : null;
}

export const SHEET_COLUMNS: SheetColumn[] = [
  {
    key: "action",
    group: "overview",
    label: "sheet_col_action",
    hint: "sheet_hint_action",
    quant: true,
    value: ({ report, t }) => {
      const action = ACTIONS[report?.deep?.action?.action ?? ""];
      return action ? { text: t(action.key), tone: action.tone, chip: true } : null;
    },
  },
  {
    key: "score",
    group: "overview",
    label: "sheet_col_score",
    hint: "sheet_hint_quant_score",
    quant: true,
    value: ({ report }) => {
      const score = num(report?.deep?.final_score, "score");
      return score == null ? null : { text: formatNumber(floorScore(score), 1), bar: score };
    },
  },
  {
    key: "rating",
    group: "overview",
    label: "danh_gia_2",
    hint: "sheet_hint_rating",
    quant: true,
    value: ({ report, t }) => {
      const rank = RANKS[report?.deep?.final_score?.rank ?? ""];
      return rank ? { text: t(rank.key), tone: rank.tone } : null;
    },
  },
  {
    key: "index_trend",
    group: "market",
    label: "sheet_col_index_trend",
    hint: "sheet_hint_index_trend",
    quant: true,
    value: ({ report, t }) => {
      const regime = REGIMES[report?.deep?.index_regime?.regime ?? ""];
      return regime ? { text: t(regime.key), tone: regime.tone } : null;
    },
  },
  { key: "sector", group: "market", label: "sheet_col_sector", hint: "sheet_hint_sector", value: notComputed },
  { key: "sector_trend", group: "market", label: "sheet_col_sector_trend", hint: "sheet_hint_sector_trend", value: notComputed },
  {
    key: "sector_return",
    group: "market",
    label: "sheet_col_sector_return",
    hint: "sheet_hint_sector_return",
    align: "right",
    value: notComputed,
  },
  {
    key: "sector_correlation",
    group: "market",
    label: "sheet_col_sector_correlation",
    hint: "sheet_hint_sector_correlation",
    align: "right",
    value: notComputed,
  },
  { key: "sector_leader", group: "market", label: "sheet_col_sector_leader", hint: "sheet_hint_sector_leader", value: notComputed },
  {
    key: "sharpe",
    group: "performance",
    label: "lbl_sharpe",
    hint: "sheet_hint_sharpe",
    align: "right",
    quant: true,
    value: ({ report }) => {
      const sharpe = num(report?.deep?.modules?.stats, "sharpe");
      return sharpe == null ? null : { text: formatNumber(sharpe, 2), tone: sharpe > 0 ? "positive" : "negative" };
    },
  },
  {
    key: "win_rate",
    group: "performance",
    label: "sheet_col_win_rate",
    hint: "sheet_hint_win_rate",
    align: "right",
    quant: true,
    value: ({ report }) => {
      const ratio = num(report?.deep?.modules?.stats, "positive_ratio");
      return ratio == null ? null : { text: formatPct(ratio, 1) };
    },
  },
  {
    key: "max_drawdown",
    group: "performance",
    label: "sheet_col_max_drawdown",
    hint: "sheet_hint_max_drawdown",
    align: "right",
    value: notComputed,
  },
  {
    key: "annual_return",
    group: "performance",
    label: "sheet_col_annual_return",
    hint: "sheet_hint_annual_return",
    align: "right",
    value: notComputed,
  },
  {
    key: "volatility",
    group: "performance",
    label: "sheet_col_volatility",
    hint: "sheet_hint_volatility",
    align: "right",
    quant: true,
    value: ({ report }) => {
      const ratio = num(report?.deep?.modules?.vol, "vol_ratio");
      return ratio == null ? null : { text: `×${formatNumber(ratio, 2)}` };
    },
  },
  {
    key: "forecast",
    group: "forecast",
    label: "sheet_col_forecast",
    hint: "sheet_hint_forecast",
    align: "right",
    quant: true,
    value: ({ report }) => signed(num(report?.deep?.agreement, "forecast_ret")),
  },
  {
    key: "net_forecast",
    group: "forecast",
    label: "sheet_col_net_forecast",
    hint: "sheet_hint_net_forecast",
    align: "right",
    quant: true,
    value: ({ report }) => signed(num(report?.deep?.agreement, "net_forecast_ret")),
  },
  {
    key: "adv20",
    group: "liquidity",
    label: "sheet_col_adv20",
    hint: "sheet_hint_adv20",
    align: "right",
    quant: true,
    value: ({ report }) => {
      const adv = num(report?.deep?.liquidity, "adv20_vnd");
      return adv == null ? null : { text: formatNumber(adv / 1e9, 1) };
    },
  },
  {
    key: "capacity",
    group: "liquidity",
    label: "sheet_col_capacity",
    hint: "sheet_hint_capacity",
    align: "right",
    value: notComputed,
  },
  {
    key: "gap95",
    group: "liquidity",
    label: "sheet_col_gap95",
    hint: "sheet_hint_gap95",
    align: "right",
    value: notComputed,
  },
  {
    key: "entry",
    group: "trade",
    label: "sheet_col_entry",
    hint: "sheet_hint_entry",
    align: "right",
    quant: true,
    value: ({ report }) => plan(report, "entry"),
  },
  {
    key: "stop_loss",
    group: "trade",
    label: "sheet_col_stop_loss",
    hint: "sheet_hint_stop_loss",
    align: "right",
    quant: true,
    value: ({ report }) => plan(report, "stop_loss"),
  },
  {
    key: "take_profit_1",
    group: "trade",
    label: "sheet_col_tp1",
    hint: "sheet_hint_tp1",
    align: "right",
    quant: true,
    value: ({ report }) => plan(report, "tp1") ?? plan(report, "take_profit"),
  },
  {
    key: "take_profit_2",
    group: "trade",
    label: "sheet_col_tp2",
    hint: "sheet_hint_tp2",
    align: "right",
    quant: true,
    value: ({ report }) => plan(report, "tp2"),
  },
  {
    key: "commentary",
    group: "notes",
    label: "sheet_col_commentary",
    hint: "sheet_hint_commentary",
    wide: true,
    value: notComputed,
  },
];

/** The symbol column is fixed on the left and counts as the first column. */
export const SHEET_COLUMN_COUNT = SHEET_COLUMNS.length + 1;
