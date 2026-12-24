/**
 * The published 90% band is already widened by `band_scale`; the per-session cone is not.
 * Widening the cone with the same factor and formula keeps every chart equal to the band
 * (ADR 0028, ADR 0030). A session can never leave the compounded daily price limit.
 */
export type ConeRow = { session: number; p05: number; p25: number; p50: number; p75: number; p95: number };

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const rows = (v: unknown): Record<string, unknown>[] =>
  Array.isArray(v) ? v.filter((x): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x)) : [];

/** `cone` is `deep.research.cone`, `sim` is `deep.simulation_risk`; values are returns as ratios. */
export function widenedCone(cone: unknown, sim: Record<string, unknown>): ConeRow[] {
  const k = isNum(sim.band_scale) ? sim.band_scale : 1;
  const limit = isNum(sim.price_limit_pct) && sim.price_limit_pct > 0 && sim.price_limit_pct < 1 ? sim.price_limit_pct : null;
  const out = rows(cone).flatMap((r): ConeRow[] => {
    const v = [r.session, r.p05, r.p25, r.p50, r.p75, r.p95];
    if (!v.every(isNum)) return [];
    const [session, p05, p25, p50, p75, p95] = v as number[];
    const mid = (Math.log1p(p05) + Math.log1p(p95)) / 2;
    const lowest = limit == null ? -Infinity : (1 - limit) ** session - 1;
    const highest = limit == null ? Infinity : (1 + limit) ** session - 1;
    const wide = (x: number) => Math.min(highest, Math.max(lowest, Math.expm1(mid + k * (Math.log1p(x) - mid))));
    // The median keeps its simulated value, so the inner band must not cross it.
    return [{ session, p05: wide(p05), p25: Math.min(wide(p25), p50), p50, p75: Math.max(wide(p75), p50), p95: wide(p95) }];
  });
  const last = out[out.length - 1];
  if (last && isNum(sim.return_p05) && isNum(sim.return_p95) && last.session === sim.horizon_sessions) {
    last.p05 = sim.return_p05;
    last.p95 = sim.return_p95;
    if (isNum(sim.return_p50)) last.p50 = sim.return_p50;
  }
  return out;
}
