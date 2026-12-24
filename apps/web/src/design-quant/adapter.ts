import type { AnalysisReport as Ours, DeepReport } from "@/lib/api";
import type { AnalysisReport as Design, QuantResearch, ReportSection } from "./lib/api/analysis";
import { factorLabels } from "./lib/quant-factors";
import { widenedCone } from "./lib/widened-cone";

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

  const vol = m("vol"), sr = m("sr"), idx = obj(deep.index_regime);
  const ac = obj(m("ac").autocorr);
  const bps = (v: unknown): number | null => (num(v) == null ? null : (num(v) as number) / 100);
  const probs = obj(hmm.probabilities);
  const lags = Object.keys(ac)
    .filter((k) => num(ac[k]) != null)
    .sort((x, y) => Number(x.split("_")[1]) - Number(y.split("_")[1]));
  const n = report.bars_count ?? num(dq.sessions);
  const dir = (v: unknown): string | null => (num(v) == null ? null : (num(v) as number) > 0 ? "UP" : (num(v) as number) < 0 ? "DOWN" : "FLAT");
  const TIMING: Record<string, string> = { READY: "Sẵn sàng", WATCH: "Theo dõi", BLOCKED: "Bị chặn" };
  const rs = obj(deep.research);
  const rows = (v: unknown): Obj[] => (Array.isArray(v) ? v.map(obj) : []);
  const series = (v: unknown): number[] => (Array.isArray(v) ? v.filter((x): x is number => num(x) != null) : []);
  const entry = num(plan.entry);
  const toPrice = (ret: unknown): number | null => (entry == null || num(ret) == null ? null : Math.round(entry * (1 + (num(ret) as number))));
  const bins = (v: unknown) =>
    rows(v).flatMap((b) => {
      const lo = num(b.lower), hi = num(b.upper), p = num(b.probability);
      return lo == null || hi == null || p == null ? [] : [{ lowerPct: lo * 100, upperPct: hi * 100, returnPct: ((lo + hi) / 2) * 100, probabilityPct: p * 100 }];
    });
  const drawdown = rows(rs.drawdown).flatMap((p) => (typeof p.date === "string" && num(p.value) != null ? [{ date: p.date, value: num(p.value) as number }] : []));
  const ddByDate = new Map(drawdown.map((p) => [p.date, p.value * 100]));
  const tp1 = valid ? num(plan.tp1) : null, tp2 = valid ? num(plan.tp2) : null;
  const account = num(plan.account_size_vnd);
  const roundtrip = num(cost.roundtrip_bps);
  const stop = num(plan.stop_loss), target = tp2 ?? num(plan.take_profit);
  const rrNet =
    valid && entry != null && stop != null && target != null && roundtrip != null && entry > stop
      ? (target - entry - (roundtrip / 10_000) * entry) / (entry - stop + (roundtrip / 10_000) * entry)
      : null;
  const voters = Array.isArray(agr.voters) ? agr.voters.map(obj) : [];

  const sections: Record<string, ReportSection> = {
    statistics: section(usable(stats), {
      stats: {
        sharpe: num(stats.sharpe),
        ann_vol_pct: pct(stats.annualized_vol),
        mean_daily_pct: pct(stats.mean_daily),
        std_daily_pct: pct(stats.std_daily),
        min_daily_pct: pct(stats.min_daily),
        max_daily_pct: pct(stats.max_daily),
        positive_ratio_pct: pct(stats.positive_ratio),
        max_dd_pct: pct(stats.max_drawdown),
        sortino: num(stats.sortino),
      },
      n,
    }),
    distribution: section(usable(dist), {
      dist: {
        verdict: { is_gaussian: dist.is_gaussian ?? null },
        skewness: num(dist.skew),
        excess_kurtosis: num(dist.excess_kurtosis),
        jarque_bera: num(dist.jarque_bera),
        jarque_bera_p: num(dist.jarque_bera_p),
        reject_count: num(dist.reject_count),
      },
    }),
    volatility: section(usable(vol), {
      vol: { vol_10_pct: pct(vol.vol_10), vol_20_pct: pct(vol.vol_20), vol_60_pct: pct(vol.vol_60), vol_ratio: num(vol.vol_ratio) },
    }),
    autocorrelation: section(lags.length > 0 && m("ac").available !== false, {
      ac: {
        lags: lags.map((k) => ({ lag: Number(k.split("_")[1]), value: num(ac[k]) as number })),
        band: n && n > 0 ? 1.96 / Math.sqrt(n) : null,
        n,
      },
    }),
    arima: section(usable(arima), {
      arima: {
        best: { order: arima.order ?? null, aic: num(arima.aic), bic: num(arima.bic) },
        stationarity: { adf_p: num(arima.adf_p), stationary: arima.stationary ?? null },
        forecast: { prices: series(arima.forecast_path).map(toPrice).filter((x): x is number => x != null) },
        forecast_path_pct: series(arima.forecast_path).map((v) => v * 100),
        next_return_pct: pct(arima.next_return_forecast),
        sigma_pct: pct(arima.sigma),
        coefficients: Array.isArray(arima.coefficients) ? arima.coefficients : null,
      },
    }),
    garch: section(usable(garch), {
      garch: {
        garch: {
          current_vol_pct: pct(garch.conditional_vol_daily),
          annual_vol_pct: pct(garch.conditional_vol_annualized),
          forecast_vol_daily_pct: pct(garch.forecast_vol_daily),
          forecast_vol: series(garch.vol_forecast_path).map((v) => v * 100),
          half_life: num(garch.half_life),
          alpha: num(garch.alpha),
          beta: num(garch.beta),
          persistence: num(garch.persistence),
          omega: num(garch.omega),
          log_likelihood: num(garch.log_likelihood),
        },
      },
    }),
    hmm: section(usable(hmm), {
      hmm: {
        current: hmm.state ?? null,
        method: hmm.probabilities == null ? "Dự phòng MA20/MA50 + lợi suất 20 phiên" : "HMM",
        prob_pct: typeof hmm.state === "string" ? pct(probs[hmm.state]) : null,
        state_probs: hmm.probabilities == null ? null : { BULL: pct(probs.BULL), SIDEWAY: pct(probs.SIDEWAY), BEAR: pct(probs.BEAR) },
      },
    }),
    technical: section(usable(trend) || usable(flow) || usable(alpha), {
      flow: { cmf: num(flow.cmf_20) },
      trend: { direction: trend.direction ?? null, er: num(trend.efficiency_ratio_20), r2: num(trend.r_squared), slope_pct: num(trend.slope_annualized_pct) },
      alpha: {
        composite_pct: pct(alpha.alpha_composite),
        jensen_daily_pct: pct(alpha.jensen_alpha_daily),
        cross_sectional: { rs_10d_pct: pct(alpha.rs_10d), rs_20d_pct: pct(alpha.rs_20d), beta: num(alpha.beta) },
      },
    }),
    support_resistance: section(usable(sr), {
      sr: {
        support: vnd(sr.support),
        resistance: vnd(sr.resistance),
        support_levels: num(sr.support_levels),
        resistance_levels: num(sr.resistance_levels),
        price: vnd(plan.entry),
      },
    }),
    directional_alpha: section(usable(mom) || usable(hurst) || usable(mr), {
      momentum_alpha: { score: num(mom.score), direction: dir(mom.direction), proj_pct: pct(mom.proj_pct_10) },
      hurst: { hurst: num(hurst.hurst), regime: hurst.regime ?? null },
      conditional_mr: {
        active: num(mr.direction) == null ? null : num(mr.direction) !== 0,
        proj_pct: pct(mr.proj_pct_10),
        z_ma20_atr: num(mr.z_vs_ma20_atr),
      },
      lightgbm_cross_sectional: { available: false, proj_pct: null },
    }),
    agreement: section(Object.keys(agr).length > 0, {
      fcast: {
        ensemble_ret_pct: pct(agr.forecast_ret),
        net_ret_pct: pct(agr.net_forecast_ret),
        direction: dir(agr.direction),
        active_models: num(agr.active_models),
        // One voter always agrees with itself, so its 100% says nothing.
        agreement_pct: (num(agr.active_models) ?? 0) >= 2 ? pct(agr.agreement) : null,
        coverage_pct: pct(agr.coverage),
        support_pct: pct(agr.support),
        signal_strong: typeof agr.signal_strong === "boolean" ? agr.signal_strong : null,
        timing: typeof agr.timing === "string" ? TIMING[agr.timing] ?? agr.timing : null,
        horizon,
        voters: voters.map((v) => ({
          model: typeof v.model === "string" ? v.model : "",
          weight_pct: pct(v.weight),
          direction: num(v.direction),
          forecast_pct: pct(v.forecast_ret),
          available: v.available !== false,
        })),
      },
    }),
    simulation_risk: section(sim.available !== false && Object.keys(sim).length > 0, {
      simulation_risk: {
        horizon,
        sims: num(sim.sims),
        mc: {
          vol_source: sim.innovations === "garch-filtered-bootstrap" ? "GARCH (lấy mẫu lịch sử đã lọc)" : "Lấy mẫu lịch sử",
          p05_pct: pct(sim.return_p05),
          p50_pct: pct(sim.return_p50),
          p95_pct: pct(sim.return_p95),
          vol_daily_pct: pct(sim.vol_daily),
          drift_daily_pct: pct(sim.drift_daily_shrunk),
          price_limit_pct: pct(sim.price_limit_pct),
        },
        lock_risk: { prob_loss_gt_3pct: pct(sim.lock_risk_prob_loss_gt_3pct), lock_sessions: num(plan.min_hold_sessions) },
      },
    }),
    market: section(typeof idx.regime === "string" && idx.regime !== "UNKNOWN", {
      market: {
        regime: idx.regime ?? null,
        ret_1d_pct: pct(idx.ret_1d),
        ret_5d_pct: pct(idx.ret_5d),
        ret_20d_pct: pct(idx.ret_20d),
        ma20: num(idx.ma20),
        ma50: num(idx.ma50),
      },
    }),
    costs: section(num(cost.roundtrip_bps) != null, {
      costs: {
        gross_forecast_pct: pct(agr.forecast_ret),
        roundtrip_cost_pct: bps(cost.roundtrip_bps),
        net_forecast_pct: pct(agr.net_forecast_ret),
        commission_side_pct: bps(cost.commission_bps_per_side),
        sell_tax_pct: bps(cost.sell_tax_bps),
        slippage_side_pct: bps(cost.slippage_bps_per_side),
        min_net_forecast_pct: pct(cost.min_net_forecast),
      },
    }),
    trade_plan: section(Object.keys(plan).length > 0, {
      sl: {
        entry: vnd(plan.entry),
        sl_swing: valid ? vnd(plan.stop_loss) : null,
        tp1: tp1 != null ? vnd(tp1) : valid ? vnd(plan.take_profit) : null,
        tp2: tp2 != null ? vnd(tp2) : null,
        rr2: tp2 != null ? num(plan.reward_risk) : null,
        rr_net_cost: rrNet,
        stop_pct: valid ? pct(plan.stop_pct) : null,
        target_pct: valid ? pct(plan.target_pct) : null,
        reward_risk: valid ? num(plan.reward_risk) : null,
      },
      atr: {
        atr14: vnd(plan.atr14),
        stop_multiple: num(plan.stop_atr_multiple),
        target_multiple: num(plan.target_atr_multiple),
        expectancy: num(plan.expectancy_atr),
        cost: num(plan.cost_atr),
        expectancy_net: num(plan.expectancy_net_atr),
      },
      // Position size is only meaningful once the model itself reaches its entry conditions.
      pos: valid && executable
        ? {
            shares: num(plan.quantity_shares),
            value: vnd(plan.position_value_vnd),
            max_loss: vnd(plan.risk_vnd),
            risk_pct_nav: account && num(plan.risk_vnd) != null ? ((num(plan.risk_vnd) as number) / account) * 100 : null,
            pct_acct: account && num(plan.position_value_vnd) != null ? ((num(plan.position_value_vnd) as number) / account) * 100 : null,
          }
        : {},
      account: {
        size: vnd(plan.account_size_vnd),
        max_risk_pct: pct(plan.max_position_risk_pct),
        settlement: plan.settlement ?? null,
        min_hold: num(plan.min_hold_sessions),
      },
      sizing_mode: valid && executable ? "ATR · rủi ro cố định trên vốn tham chiếu" : null,
    }),
    liquidity: section(Object.keys(liq).length > 0, {
      liquidity: { pass: liq.meets_min_adv20 ?? null, adv20_value_vnd: vnd(liq.adv20_vnd), tier: liq.tier ?? null },
    }),
    data_quality: section(Object.keys(dq).length > 0, {
      data_quality: { status: dq.status ?? null, score: num(dq.score), sessions: num(dq.sessions), hard_fail: typeof dq.hard_fail === "boolean" ? dq.hard_fail : null },
    }),
    decision: section(num(final.score) != null, {
      rec: { score: num(final.score), regime_multiplier: num(final.regime_multiplier) },
      action: { action: actionCode, executable },
    }),
    commentary: section(false, {}, "NOT_PROVIDED"),
  };

  const factors = obj(final.factors);
  const research: QuantResearch = {
    schema_version: 1,
    symbol: report.symbol ?? "",
    units: { price: "VND", return: "pct" },
    observations: num(rs.observations) ?? report.bars_count,
    start: typeof rs.start === "string" ? rs.start : null,
    end: typeof rs.end === "string" ? rs.end : report.last_session ?? null,
    horizon_sessions: num(rs.horizon_sessions) ?? horizon,
    simulation_count: num(rs.simulation_count) ?? num(sim.sims) ?? undefined,
    cone: widenedCone(rs.cone, sim).flatMap((p) => {
      const q = [p.p05, p.p25, p.p50, p.p75, p.p95].map(toPrice);
      return q.some((x) => x == null)
        ? []
        : [{ session: p.session, p05: q[0] as number, p25: q[1] as number, p50: q[2] as number, p75: q[3] as number, p95: q[4] as number }];
    }),
    distribution: bins(rs.terminal_distribution),
    return_distribution: bins(rs.return_distribution),
    regime: rows(rs.regime).flatMap((p) =>
      typeof p.date === "string" && typeof p.state === "string" ? [{ date: p.date, state: p.state, valuePct: ddByDate.get(p.date) ?? 0 }] : [],
    ),
    drawdown: drawdown.map((p) => ({ date: p.date, valuePct: p.value * 100 })),
    factors: Object.keys(factorLabels).flatMap((id) => {
      const value = num(factors[id]);
      return value == null ? [] : [{ id, label: factorLabels[id], value, min: 0, max: 100 }];
    }),
    risk_metrics: [
      ["var_95", "VaR 95% cuối kỳ", obj(rs.risk_metrics).var_95],
      ["cvar_95", "CVaR 95% cuối kỳ", obj(rs.risk_metrics).cvar_95],
      ["lock_risk", "Giá giảm hơn 3% cuối kỳ", sim.lock_risk_prob_loss_gt_3pct],
    ].flatMap(([id, label, v]) => (num(v) == null ? [] : [{ id: id as string, label: label as string, value: pct(v) as number, unit: "%" }])),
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
