// Dựng header, board, trang kết quả và chi tiết từ ScreeningRun của engine (chế độ sample).

import type {
  BoardRow,
  ExcludedSymbol,
  ScreeningBoard,
  ScreeningDetail,
  ScreeningGroup,
  ScreeningPage,
  ScreeningRun,
  ScreeningRunHeader,
  Slot,
  SlotFilter,
  SymbolResult,
} from "../api/types";
import { ApiHttpError } from "./http";
import { loadScreeningRun } from "./sample-data";
import { consumeScreeningView, screeningQuota } from "./sample-state";

const SLOTS: Slot[] = ["AM", "PM"];

export function parseSlot(v: string | null): SlotFilter {
  const s = (v ?? "ALL").toUpperCase();
  if (s === "ALL" || s === "AM" || s === "PM") return s;
  throw new ApiHttpError(400, "INVALID_SLOT", "slot phải là ALL, AM hoặc PM.");
}

export function parseGroup(v: string | null): ScreeningGroup {
  const s = (v ?? "OVERALL").toUpperCase();
  if (s === "OVERALL" || s === "DISTRIBUTION") return s;
  throw new ApiHttpError(400, "INVALID_GROUP", "group phải là OVERALL hoặc DISTRIBUTION.");
}

export function header(run: ScreeningRun): ScreeningRunHeader {
  const { results: _r, rankings, ...rest } = run;
  void _r;
  return { ...rest, n_ranked_overall: rankings.overall.length, n_ranked_distribution: rankings.distribution.length };
}

/** Run mới nhất theo slot; ALL lấy run công bố muộn nhất. */
export async function latestRun(slot: SlotFilter): Promise<ScreeningRun> {
  if (slot !== "ALL") return loadScreeningRun(slot);
  const runs = await Promise.all(SLOTS.map(loadScreeningRun));
  return runs.sort((a, b) => Date.parse(b.generated_at) - Date.parse(a.generated_at) || (b.slot === "PM" ? 1 : -1))[0];
}

/** Giải run_id; "latest" là bí danh của run mới nhất theo slot. */
export async function resolveRun(runId: string, slot: SlotFilter = "ALL"): Promise<ScreeningRun> {
  if (runId === "latest") return latestRun(slot);
  for (const s of SLOTS) {
    const r = await loadScreeningRun(s);
    if (r.run_id === runId) return r;
  }
  throw new ApiHttpError(404, "RUN_NOT_FOUND", "Không tìm thấy lần quét.");
}

function row(r: SymbolResult, rank: number): BoardRow {
  return {
    rank,
    symbol: r.symbol,
    exchange: r.exchange,
    sector: r.sector,
    status: r.status,
    assessment: r.assessment,
    overall_score: r.overall_score,
    composite: r.composite,
    label: r.label,
    tier: r.tier,
    group_scores: {
      strong: r.groups.strong?.score ?? null,
      accumulation: r.groups.accumulation?.score ?? null,
      distribution: r.groups.distribution?.score ?? null,
    },
    price_summary: r.price_summary,
    volume_context: r.volume_context,
    rejection_reasons: r.rejection_reasons,
  };
}

function rows(run: ScreeningRun, group: ScreeningGroup): BoardRow[] {
  const by = new Map(run.results.map((r) => [r.symbol, r]));
  const order = group === "OVERALL" ? run.rankings.overall : run.rankings.distribution;
  return order.flatMap((sym, i) => (by.has(sym) ? [row(by.get(sym)!, i + 1)] : []));
}

export function board(run: ScreeningRun): ScreeningBoard {
  const ranked = new Set([...run.rankings.overall, ...run.rankings.distribution]);
  const excluded: ExcludedSymbol[] = run.results
    .filter((r) => !ranked.has(r.symbol))
    .map((r) => ({
      symbol: r.symbol,
      exchange: r.exchange,
      sector: r.sector,
      status: r.status,
      rejection_reasons: r.rejection_reasons,
    }));
  return {
    run: header(run),
    quota: screeningQuota(),
    groups: { OVERALL: rows(run, "OVERALL"), DISTRIBUTION: rows(run, "DISTRIBUTION") },
    excluded,
  };
}

export function page(run: ScreeningRun, group: ScreeningGroup, cursor: string | null, limit: number): ScreeningPage {
  const all = rows(run, group);
  const start = Math.max(0, Number(cursor) || 0);
  const items = all.slice(start, start + limit);
  return { run: header(run), group, items, next_cursor: start + limit < all.length ? String(start + limit) : null };
}

export function detail(run: ScreeningRun, symbol: string): ScreeningDetail {
  const result = run.results.find((r) => r.symbol === symbol.toUpperCase());
  if (!result) throw new ApiHttpError(404, "SYMBOL_NOT_FOUND", "Không tìm thấy mã trong lần quét này.");
  const pos = (list: string[]) => (list.includes(result.symbol) ? list.indexOf(result.symbol) + 1 : null);
  return {
    run: header(run),
    result,
    ranks: { overall: pos(run.rankings.overall), distribution: pos(run.rankings.distribution) },
  };
}

/** Header quota cho phản hồi board/detail. */
export function quotaHeaders(runId: string): Record<string, string> {
  const q = consumeScreeningView(runId);
  return {
    "x-quota-limit": q.limit === null ? "unlimited" : String(q.limit),
    "x-quota-remaining": q.remaining === null ? "unlimited" : String(q.remaining),
    ...(q.reset_at ? { "x-quota-reset": q.reset_at } : {}),
  };
}
