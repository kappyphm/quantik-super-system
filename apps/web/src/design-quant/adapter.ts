import type { AnalysisReport as Ours, DeepReport } from "@/lib/api";
import type { AnalysisReport as Design, QuantResearch, ReportSection } from "./lib/api/analysis";
import { factorLabels } from "./lib/quant-factors";

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
/** Ratio → percent. Unit conversion only; no value is re-estimated. */
/** VND prices are shown as whole đồng. */
const vnd = (v: unknown): number | null => (num(v) == null ? null : Math.round(num(v) as number));
const pct = (v: unknown): number | null => (num(v) == null ? null : (num(v) as number) * 100);

function section(available: boolean, metrics: Obj, reason = "COMPONENT_UNAVAILABLE"): ReportSection {
  return available
    ? { status: "AVAILABLE", reason_codes: [], metrics, units: {} }
    : { status: "UNAVAILABLE", reason_codes: [reason], metrics: {}, units: {} };
}

const DATA_ISSUES: Record<string, string> = {
  STALE_DATA: "Dữ liệu chưa cập nhật phiên gần nhất.",
  MISSING_SESSIONS: "Thiếu một số phiên giao dịch.",
  SHORT_HISTORY: "Lịch sử giá ngắn.",
  INSUFFICIENT_HISTORY: "Lịch sử giá ngắn.",
  ZERO_VOLUME: "Có phiên không có khối lượng.",
  ZERO_VOLUME_RATIO: "Có phiên không có khối lượng.",
  OHLC_INCONSISTENT: "Có nến giá bất thường.",
  NON_POSITIVE_PRICE: "Có nến giá bất thường.",
  DUPLICATE_DATES: "Có nến giá bất thường.",
  BAD_DATES: "Có nến giá bất thường.",
  FUTURE_DATA: "Có nến giá bất thường.",
  INDEX_UNAVAILABLE: "Thiếu dữ liệu VNINDEX.",
};

const usable = (m: Obj) => Object.keys(m).length > 0 && m.available !== false;

/**
 * Presents the analysis service payload (`report.deep`) in the report layout of the
 * QuanTik---Design reader. Values the service does not publish stay missing.
 */
export function toDesignReport(report: Ours, meta: { reportId?: string | null; jobId?: string | null; createdAt?: string | null } = {}): Design {
  const deep: DeepReport = report.deep ?? {};
  const mods = obj(deep.modules);
  const m = (name: string) => obj(mods[name]);
  const plan = obj(deep.trade_plan);
  const sim = obj(deep.simulation_risk);
  const agr = obj(deep.agreement);
  const cost = obj(deep.cost);
  const liq = obj(deep.liquidity);
  const dq = obj(deep.data_quality);
  const final = obj(deep.final_score);
  const action = obj(deep.action);
  const horizon = num(sim.horizon_sessions) ?? 10;
  const stats = m("stats"), dist = m("dist"), arima = m("arima"), garch = m("garch"), hmm = m("hmm");
  const alpha = m("alpha"), trend = m("trend"), flow = m("flow"), mom = m("momentum_alpha"), hurst = m("hurst"), mr = m("mean_reversion");
  const valid = plan.valid === true;
  const actionCode = typeof action.action === "string" ? action.action : null;
  const executable = actionCode === "BUY_NOW";

  const sections: Record<string, ReportSection> = {
    statistics: section(usable(stats), {
      stats: { sharpe: num(stats.sharpe), ann_vol_pct: pct(stats.annualized_vol) },
      n: report.bars_count ?? null,
    }),
    hmm: section(usable(hmm), {
      hmm: { current: hmm.state ?? null, method: hmm.probabilities == null ? "Dự phòng MA20/MA50 + lợi suất 20 phiên" : "HMM", prob_pct: null, state_probs: null },
    }),
    garch: section(usable(garch), {
      garch: {
        garch: {
          current_vol_pct: pct(garch.conditional_vol_daily),
          alpha: num(garch.alpha),
          beta: num(garch.beta),
          persistence: num(garch.persistence),
          forecast_vol: pct(garch.forecast_vol_daily),
        },
      },
    }),
    simulation_risk: section(sim.available !== false && Object.keys(sim).length > 0, {
      simulation_risk: {
        horizon,
        mc: { vol_source: sim.innovations === "garch-filtered-bootstrap" ? "GARCH (lấy mẫu lịch sử đã lọc)" : "Lấy mẫu lịch sử" },
        lock_risk: { prob_loss_gt_3pct: pct(sim.lock_risk_prob_loss_gt_3pct) },
      },
    }),
    directional_alpha: section(usable(mom) || usable(hurst), {
      momentum_alpha: { score: num(mom.score) },
      hurst: { hurst: num(hurst.hurst), regime: hurst.regime ?? null },
      conditional_mr: { active: num(mr.direction) == null ? null : num(mr.direction) !== 0 },
      lightgbm_cross_sectional: { available: false, proj_pct: null },
    }),
    agreement: section(Object.keys(agr).length > 0, {
      fcast: {
        ensemble_ret_pct: pct(agr.forecast_ret),
        agreement_pct: pct(agr.agreement),
        coverage_pct: pct(agr.coverage),
        support_pct: pct(agr.support),
        horizon,
      },
    }),
    trade_plan: section(Object.keys(plan).length > 0, {
      sl: {
        entry: vnd(plan.entry),
        sl_swing: valid ? vnd(plan.stop_loss) : null,
        tp1: valid ? vnd(plan.take_profit) : null,
        tp2: null,
      },
      pos: valid ? { shares: num(plan.quantity_shares), value: vnd(plan.position_value_vnd), max_loss: vnd(plan.risk_vnd) } : {},
      sizing_mode: valid ? "ATR · rủi ro cố định trên vốn tham chiếu" : null,
    }),
    costs: section(num(cost.roundtrip_bps) != null, {
      costs: {
        gross_forecast_pct: pct(agr.forecast_ret),
        roundtrip_cost_pct: num(cost.roundtrip_bps) == null ? null : (num(cost.roundtrip_bps) as number) / 100,
        net_forecast_pct: pct(agr.net_forecast_ret),
      },
    }),
    technical: section(usable(trend) || usable(flow) || usable(alpha), {
      flow: { cmf: num(flow.cmf_20) },
      trend: { er: num(trend.efficiency_ratio_20), r2: null, slope_pct: num(trend.slope_annualized_pct) },
      alpha: { cross_sectional: { rs_20d_pct: pct(alpha.rs_20d), beta: num(alpha.beta) } },
    }),
    context: section(false, {}, "SYMBOL_SECTOR_UNAVAILABLE"),
    distribution: section(usable(dist), {
      dist: { verdict: { is_gaussian: dist.is_gaussian ?? null }, skewness: num(dist.skew), excess_kurtosis: num(dist.excess_kurtosis) },
    }),
    arima: section(usable(arima), {
      arima: { best: { order: arima.order ?? null, aic: num(arima.aic), bic: null }, stationarity: { adf_p: null, stationary: arima.stationary ?? null } },
    }),
    liquidity: section(Object.keys(liq).length > 0, {
      liquidity: { pass: liq.meets_min_adv20 ?? null, adv20_value_vnd: vnd(liq.adv20_vnd), value_ratio_5_20: null },
    }),
    data_quality: section(Object.keys(dq).length > 0, {
      data_quality: { status: dq.status ?? null, score: num(dq.score) },
    }),
    decision: section(num(final.score) != null, {
      rec: { score: num(final.score) },
      action: { action: actionCode, executable, gate_pass: null },
    }),
    commentary: section(false, {}, "NOT_PROVIDED"),
  };

  const factors = obj(final.factors);
  const research: QuantResearch = {
    schema_version: 1,
    symbol: report.symbol ?? "",
    units: { price: "VND", return: "pct" },
    observations: report.bars_count,
    end: report.last_session ?? null,
    horizon_sessions: horizon,
    simulation_count: num(sim.sims) ?? undefined,
    cone: [],
    distribution: [],
    regime: [],
    drawdown: [],
    factors: Object.keys(factorLabels).flatMap((id) => {
      const value = num(factors[id]);
      return value == null ? [] : [{ id, label: factorLabels[id], value, min: 0, max: 100 }];
    }),
    risk_metrics:
      num(sim.lock_risk_prob_loss_gt_3pct) == null
        ? []
        : [{ id: "lock_risk", label: "Lỗ trên 3% cuối kỳ", value: pct(sim.lock_risk_prob_loss_gt_3pct) as number, unit: "%" }],
  };

  return {
    report_id: meta.reportId ?? "",
    schema_version: "1.0",
    job_id: meta.jobId ?? "",
    symbol: report.symbol ?? "",
    target_session: report.last_session ?? null,
    // stamp() renders null as a dash; an empty string would be an invalid date.
    evaluated_at: (report.generated_at || meta.createdAt || null) as string,
    data_as_of: report.last_session ?? "",
    input_mode: "COMPLETED_DAILY",
    sections,
    decision: { action: actionCode, executable, reason_codes: Array.isArray(action.reason_codes) ? action.reason_codes : [] },
    commentary: {},
    warnings: Array.isArray(dq.deductions)
      ? [...new Set(dq.deductions.map((d) => DATA_ISSUES[String(obj(d).code)] ?? "Dữ liệu có điểm bị trừ khi kiểm tra chất lượng."))]
      : [],
    versions: { policy: deep.policy ?? null },
    research,
  };
}
