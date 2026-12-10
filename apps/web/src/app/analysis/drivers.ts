import type { DeepReport } from "@/lib/api";
import type { DictionaryKey } from "@/lib/i18n";

export const FACTOR_LABELS: Record<string, DictionaryKey> = {
  sharpe: "qm_f_sharpe",
  forecast_ret: "qm_f_forecast_ret",
  forecast_conf: "qm_f_forecast_conf",
  cmf: "qm_f_cmf",
  trend_quality: "qm_f_trend_quality",
  alpha_composite: "qm_f_alpha",
  hmm_regime: "qm_f_hmm",
  lock_safety: "qm_f_lock_safety",
  vol_regime: "qm_f_vol_regime",
  distribution_quality: "qm_f_distribution",
  liquidity: "qm_f_liquidity",
  data_quality: "qm_f_data_quality",
};

export type Driver = {
  key: string;
  value: number;
  weight: number;
  /** value × weight: this factor's points in the raw score (0–100 scale). */
  points: number;
  /** (value − 50) × weight: pull above or below a neutral 50. */
  pull: number;
  missing: boolean;
};

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** The engine scores a missing input as a neutral 50; flag those inputs. */
function missingInputs(deep: DeepReport): Set<string> {
  const m = (name: string) => (deep.modules?.[name] ?? {}) as Record<string, unknown>;
  const missing = new Set<string>();
  if (num(m("stats").sharpe) == null) missing.add("sharpe");
  if (num(deep.agreement?.forecast_ret) == null) missing.add("forecast_ret");
  if (num(deep.agreement?.support) == null) missing.add("forecast_conf");
  if (num(m("flow").cmf_20) == null) missing.add("cmf");
  if (num(m("trend").efficiency_ratio_20) == null && num(m("trend").slope_daily_log) == null) missing.add("trend_quality");
  if (num(m("alpha").alpha_composite) == null) missing.add("alpha_composite");
  if (typeof m("hmm").state !== "string") missing.add("hmm_regime");
  if (num(deep.simulation_risk?.lock_risk_prob_loss_gt_3pct) == null) missing.add("lock_safety");
  if (num(m("vol").vol_ratio) == null) missing.add("vol_regime");
  if (num(m("dist").reject_count) == null) missing.add("distribution_quality");
  if (typeof deep.liquidity?.tier !== "string") missing.add("liquidity");
  return missing;
}

/** Factor contributions exactly as the final score is built: Σ value × weight, then × market multiplier. */
export function scoreDrivers(deep: DeepReport) {
  const final = deep.final_score ?? {};
  const factors = (final.factors ?? {}) as Record<string, unknown>;
  const weights = ((final as Record<string, unknown>).weights ?? {}) as Record<string, unknown>;
  const missing = missingInputs(deep);
  const drivers: Driver[] = Object.keys(FACTOR_LABELS).flatMap((key) => {
    const value = num(factors[key]);
    const weight = num(weights[key]);
    if (value == null || weight == null) return [];
    return [{ key, value, weight, points: value * weight, pull: (value - 50) * weight, missing: missing.has(key) }];
  });
  const raw = drivers.reduce((sum, d) => sum + d.points, 0);
  const multiplier = num((final as Record<string, unknown>).regime_multiplier);
  const present = drivers.filter((d) => !d.missing);
  const supports = present.filter((d) => d.pull > 0.5).sort((a, b) => b.pull - a.pull);
  const drags = present.filter((d) => d.pull < -0.5).sort((a, b) => a.pull - b.pull);
  return { drivers, raw, multiplier, score: num(final.score), supports, drags, missing: drivers.filter((d) => d.missing) };
}
