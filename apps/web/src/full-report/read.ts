import { floorScore } from "@/design-quant/lib/quant-first-screen";
import type { AnalysisReport } from "@/lib/api";
import type { Bin } from "./charts";
import { DASH, isNum } from "./format";
import { ACTIONS, PLAN_REASONS, RANKS, REASONS, VALIDATED_POLICY } from "./labels";
import type { Block, Cell, Tone } from "./types";

/* Reads the payload into the shape the report sections share, plus the small block builders. */

export type Obj = Record<string, unknown>;
export const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
export const rows = (v: unknown): Obj[] => (Array.isArray(v) ? v.map(obj) : []);
export const n = (v: unknown): number | null => (isNum(v) ? v : null);
export const s = (v: unknown): string => (typeof v === "string" ? v : "");

export const list = (items: string[]): string => (items.length < 2 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} và ${items[items.length - 1]}`);
export const plus = (v: number | null): Tone | undefined => (v == null || v === 0 ? undefined : v > 0 ? "positive" : "negative");
export const cell = (text: string, tone?: Tone): Cell => ({ text, tone, strong: true });

/** Table rows whose value is missing are dropped; the section says what is missing. */
type Reading = { name: string; value: string; reading: string; tone?: Tone };
export function readings(items: (Reading | null | false | undefined)[]): Block[] {
  const kept = items.filter((r): r is Reading => !!r && r.value !== DASH);
  if (!kept.length) return [];
  return [{
    kind: "table",
    columns: [{ label: "Chỉ số", width: 27 }, { label: "Giá trị", align: "right", width: 17 }, { label: "Cách đọc", width: 56 }],
    rows: kept.map((r) => [r.name, cell(r.value, r.tone), r.reading]),
  }];
}

/** Drops empty column groups so that a lone chart takes the full width. */
export function columns(...groups: Block[][]): Block[] {
  const kept = groups.filter((g) => g.length);
  return kept.length > 1 ? [{ kind: "columns", columns: kept }] : (kept[0] ?? []);
}

export function read(report: AnalysisReport) {
  const deep = obj(report.deep);
  const mods = obj(deep.modules);
  const mod = (name: string): Obj => {
    const m = obj(mods[name]);
    return m.available === false ? {} : m;
  };
  const sim = obj(deep.simulation_risk);
  const final = obj(deep.final_score);
  const research = obj(deep.research);
  const plan = obj(deep.trade_plan);
  return {
    symbol: report.symbol ?? "",
    session: report.last_session ?? "",
    deep,
    mod,
    plan,
    planValid: plan.valid === true,
    close: n(plan.entry),
    sim: sim.available === false ? {} : sim,
    horizon: n(sim.horizon_sessions) ?? 10,
    final,
    score: isNum(final.score) ? floorScore(final.score) : null,
    rank: RANKS[s(final.rank)],
    action: ACTIONS[s(obj(deep.action).action)],
    reasonCodes: Array.isArray(obj(deep.action).reason_codes) ? (obj(deep.action).reason_codes as unknown[]).map(String) : [],
    index: obj(deep.index_regime),
    agreement: obj(deep.agreement),
    cost: obj(deep.cost),
    liquidity: obj(deep.liquidity),
    quality: obj(deep.data_quality),
    research,
    validated: deep.policy === VALIDATED_POLICY,
  };
}
export type Data = ReturnType<typeof read>;

export const reasonText = (code: string): string | null =>
  REASONS[code] ?? (code.startsWith("PLAN_") ? (PLAN_REASONS[code.slice(5)] ? "kế hoạch giao dịch chưa hợp lệ" : null) : null);

export const bins = (v: unknown): Bin[] =>
  rows(v).flatMap((b) => (isNum(b.lower) && isNum(b.upper) && isNum(b.probability) ? [{ lower: b.lower, upper: b.upper, probability: b.probability }] : []));
