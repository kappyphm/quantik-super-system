"use client";

import type { ReactNode } from "react";
import type { AnalysisReport, DeepReport } from "@/lib/api";
import type { DictionaryKey, Translate } from "@/lib/i18n";
import { ENUMS, FieldGrid, Reading, formatValue, num, obj, type Field, type Obj, type Tone } from "@/components/quant/fields";
import { formatNumber, formatPct, formatSignedPct } from "@/components/quant/format";
import { TermHint } from "@/components/quant/term-hint";
import { BarList, ColumnChart, Gauge, StackBar, type BarRow } from "@/components/quant/visuals";



export const DATA_ISSUES: Record<string, DictionaryKey> = {
  STALE_DATA: "dq_stale_data",
  MISSING_SESSIONS: "dq_missing_sessions",
  SHORT_HISTORY: "dq_short_history",
  INSUFFICIENT_HISTORY: "dq_short_history",
  ZERO_VOLUME: "dq_zero_volume",
  ZERO_VOLUME_RATIO: "dq_zero_volume",
  OHLC_INCONSISTENT: "dq_bad_bars",
  NON_POSITIVE_PRICE: "dq_bad_bars",
  DUPLICATE_DATES: "dq_bad_bars",
  BAD_DATES: "dq_bad_bars",
  FUTURE_DATA: "dq_bad_bars",
  INDEX_UNAVAILABLE: "dq_index_unavailable",
};

const VOTERS: Record<string, DictionaryKey> = {
  momentum: "qm_m_momentum",
  conditional_mean_reversion: "qm_m_mean_reversion",
  lightgbm_cross_sectional: "qm_voter_lightgbm",
};

const SCORE_FACTORS: Record<string, DictionaryKey> = {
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

const GROUP_LABELS: Record<string, DictionaryKey> = {
  strong: "lbl_manh",
  accumulation: "lbl_tich_luy",
  distribution: "lbl_phan_phoi",
};

export type ModuleView = {
  id: string;
  title: DictionaryKey;
  about: DictionaryKey;
  available: boolean;
  body: () => ReactNode;
};

function unavailable(source: Obj): boolean {
  return source.available === false || Object.keys(source).length === 0;
}

export function buildModules(report: AnalysisReport, deep: DeepReport, t: Translate): ModuleView[] {
  const mods = obj(deep.modules);
  const m = (name: string) => obj(mods[name]);
  const plan = obj(deep.trade_plan);
  const sim = obj(deep.simulation_risk);
  const agreement = obj(deep.agreement);
  const cost = obj(deep.cost);
  const liq = obj(deep.liquidity);
  const dq = obj(deep.data_quality);
  const idx = obj(deep.index_regime);
  const final = obj(deep.final_score);
  const price = num(plan.entry);
  const n = report.bars_count ?? num(dq.sessions) ?? null;

  const simple = (
    id: string,
    title: DictionaryKey,
    about: DictionaryKey,
    source: Obj,
    fields: Field[],
    extra?: (s: Obj) => ReactNode,
  ): ModuleView => ({
    id,
    title,
    about,
    available: !unavailable(source),
    body: () => (
      <div className="grid gap-5">
        {extra ? extra(source) : null}
        <FieldGrid source={source} fields={fields} />
      </div>
    ),
  });

  const stats = m("stats");
  const dist = m("dist");
  const vol = m("vol");
  const ac = obj(m("ac").autocorr);
  const arima = m("arima");
  const garch = m("garch");
  const hmm = m("hmm");
  const alpha = m("alpha");
  const sr = m("sr");
  const trend = m("trend");
  const flow = m("flow");
  const mom = m("momentum_alpha");
  const hurst = m("hurst");
  const mr = m("mean_reversion");

  return [
    simple("stats", "qm_m_stats", "qm_about_stats", stats, [
      { key: "sharpe", label: "lbl_sharpe", hint: "qm_h_sharpe", format: "num" },
      { key: "annualized_vol", label: "qm_ann_vol", hint: "qm_h_ann_vol", format: "pct" },
      { key: "mean_daily", label: "qm_mean_daily", format: "spct3" },
      { key: "std_daily", label: "qm_std_daily", format: "pct2" },
      { key: "min_daily", label: "qm_min_daily", format: "spct2" },
      { key: "max_daily", label: "qm_max_daily", format: "spct2" },
      { key: "positive_ratio", label: "qm_positive_ratio", hint: "qm_h_positive_ratio", format: "pct" },
    ], (s) => {
      const sharpe = num(s.sharpe);
      if (sharpe == null) return null;
      const tone: Tone = sharpe >= 1 ? "positive" : sharpe >= 0 ? "neutral" : "negative";
      return (
        <>
          <Gauge value={sharpe} min={-1} max={3} tone={tone} marks={[{ at: 0, label: "0" }, { at: 1, label: "1" }, { at: 2, label: "2" }]} leftLabel={t("lbl_sharpe")} />
          <Reading tone={tone}>{t(sharpe >= 1 ? "qm_r_sharpe_good" : sharpe >= 0 ? "qm_r_sharpe_mid" : "qm_r_sharpe_bad")}</Reading>
        </>
      );
    }),
    simple("dist", "qm_m_dist", "qm_about_dist", dist, [
      { key: "skew", label: "qm_skew", hint: "qm_h_skew", format: "num3" },
      { key: "excess_kurtosis", label: "qm_kurtosis", hint: "qm_h_kurtosis", format: "num3" },
      { key: "jarque_bera", label: "qm_jb", hint: "qm_h_jb", format: "num1" },
      { key: "jarque_bera_p", label: "qm_jb_p", format: "num3" },
      { key: "is_gaussian", label: "lbl_chuan", format: "bool" },
      { key: "reject_count", label: "qm_reject_count", hint: "qm_h_reject_count", format: "int" },
    ], (s) => {
      const rows: BarRow[] = [1, 2, 3].flatMap((k) => {
        const v = num(s[`within_${k}sigma`]);
        const normal = [0.6827, 0.9545, 0.9973][k - 1];
        return v == null ? [] : [{ key: `w${k}`, label: t("qm_within_sigma", { k }), value: v, text: formatPct(v, 1), note: `(${t("qm_normal")} ${formatPct(normal, 1)})` }];
      });
      const gaussian = s.is_gaussian;
      return (
        <>
          {rows.length > 0 ? <BarList rows={rows} max={1} /> : null}
          {typeof gaussian === "boolean" ? (
            <Reading tone={gaussian ? "positive" : "neutral"}>{t(gaussian ? "qm_r_dist_normal" : "qm_r_dist_fat")}</Reading>
          ) : null}
        </>
      );
    }),
    simple("vol", "qm_m_vol", "qm_about_vol", vol, [
      { key: "vol_10", label: "qm_vol_10", format: "pct" },
      { key: "vol_20", label: "qm_vol_20", format: "pct" },
      { key: "vol_60", label: "qm_vol_60", format: "pct" },
      { key: "vol_ratio", label: "lbl_ty_le_vol", hint: "qm_h_vol_ratio", format: "num" },
    ], (s) => {
      const rows: BarRow[] = [10, 20, 60].flatMap((w) => {
        const v = num(s[`vol_${w}`]);
        return v == null ? [] : [{ key: `v${w}`, label: t("qm_vol_window", { w }), value: v, text: formatPct(v, 1) }];
      });
      const ratio = num(s.vol_ratio);
      const max = Math.max(0.2, ...rows.map((r) => r.value)) * 1.1;
      return (
        <>
          {rows.length > 0 ? <BarList rows={rows} max={max} /> : null}
          {ratio != null ? (
            <Reading tone={ratio > 1.2 ? "negative" : ratio < 0.8 ? "positive" : "neutral"}>
              {t(ratio > 1.2 ? "qm_r_vol_up" : ratio < 0.8 ? "qm_r_vol_down" : "qm_r_vol_flat")}
            </Reading>
          ) : null}
        </>
      );
    }),
    {
      id: "ac",
      title: "qm_m_ac",
      about: "qm_about_ac",
      available: !unavailable(m("ac")) && Object.keys(ac).length > 0,
      body: () => {
        const lags = Object.keys(ac)
          .filter((k) => num(ac[k]) != null)
          .sort((a, b) => Number(a.split("_")[1]) - Number(b.split("_")[1]));
        const values = lags.map((k) => num(ac[k]) as number);
        const band = n && n > 0 ? 1.96 / Math.sqrt(n) : undefined;
        const significant = band == null ? [] : lags.filter((_, i) => Math.abs(values[i]) > band).map((k) => k.split("_")[1]);
        return (
          <div className="grid gap-4">
            <ColumnChart values={values} labels={lags.map((k) => k.split("_")[1])} band={band} title={t("qm_m_ac")} />
            <p className="text-xs text-[var(--muted)]">{t("qm_ac_band_note")}</p>
            <Reading tone={significant.length > 0 ? "neutral" : "positive"}>
              {significant.length > 0 ? t("qm_r_ac_sig", { lags: significant.join(", ") }) : t("qm_r_ac_none")}
            </Reading>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-5">
              {lags.map((k, i) => (
                <div key={k} className="flex justify-between gap-2 border-b border-[var(--border)] py-1.5 text-sm">
                  <dt className="text-[var(--muted)]">{t("qm_lag_x", { k: k.split("_")[1] })}</dt>
                  <dd className="font-mono">{formatNumber(values[i], 3)}</dd>
                </div>
              ))}
            </dl>
          </div>
        );
      },
    },
    simple("arima", "qm_m_arima", "qm_about_arima", arima, [
      { key: "next_return_forecast", label: "lbl_du_bao_1_phien", hint: "qm_h_arima_fc", format: "spct2" },
      { key: "sigma", label: "qm_sigma", format: "pct2" },
      { key: "aic", label: "qm_aic", hint: "qm_h_aic", format: "num1" },
      { key: "stationary", label: "qm_stationary", hint: "qm_h_stationary", format: "bool" },
    ], (s) => {
      const order = Array.isArray(s.order) ? s.order : null;
      const coefs = Array.isArray(s.coefficients) ? s.coefficients.map((c) => num(c)).filter((c): c is number => c != null) : [];
      const fc = num(s.next_return_forecast);
      return (
        <>
          <div className="flex flex-wrap gap-3 text-sm">
            {order ? (
              <span className="rounded bg-[var(--background)] px-3 py-2">
                {t("qm_order")}: <b className="font-mono">AR({String(order[0])})</b>
              </span>
            ) : null}
            {coefs.length > 0 ? (
              <span className="rounded bg-[var(--background)] px-3 py-2">
                {t("qm_coefficients")}: <b className="font-mono">{coefs.map((c) => formatNumber(c, 4)).join(" · ")}</b>
              </span>
            ) : null}
          </div>
          {fc != null ? (
            <Reading tone={fc > 0 ? "positive" : fc < 0 ? "negative" : "neutral"}>{t("qm_r_arima", { v: formatSignedPct(fc, 2) })}</Reading>
          ) : null}
        </>
      );
    }),
    simple("garch", "qm_m_garch", "qm_about_garch", garch, [
      { key: "conditional_vol_annualized", label: "lbl_vol_garch_nam", hint: "qm_h_garch_vol", format: "pct" },
      { key: "conditional_vol_daily", label: "qm_cond_vol_daily", format: "pct2" },
      { key: "forecast_vol_daily", label: "qm_forecast_vol_daily", format: "pct2" },
      { key: "alpha", label: "qm_garch_alpha", hint: "qm_h_garch_alpha", format: "num3" },
      { key: "beta", label: "qm_garch_beta", hint: "qm_h_garch_beta", format: "num3" },
      { key: "persistence", label: "qm_persistence", hint: "qm_h_persistence", format: "num3" },
      { key: "omega", label: "qm_omega", format: "exp" },
      { key: "log_likelihood", label: "qm_loglik", format: "num1" },
    ], (s) => {
      const p = num(s.persistence);
      if (p == null) return null;
      return (
        <>
          <Gauge value={p} min={0} max={1} tone={p >= 0.95 ? "negative" : "neutral"} marks={[{ at: 0.95, label: "0,95" }]} leftLabel={t("qm_persistence")} />
          <Reading tone={p >= 0.95 ? "neutral" : "positive"}>{t(p >= 0.95 ? "qm_r_garch_long" : "qm_r_garch_short")}</Reading>
        </>
      );
    }),
    simple("hmm", "qm_m_hmm", "qm_about_hmm", hmm, [
      { key: "state", label: "lbl_trang_thai", format: "enum" },
    ], (s) => {
      const state = typeof s.state === "string" ? s.state : null;
      return (
        <>
          <div className="grid grid-cols-3 gap-2">
            {["BEAR", "SIDEWAY", "BULL"].map((key) => (
              <div
                key={key}
                className={`rounded border p-3 text-center text-sm transition-all duration-500 ${
                  state === key ? "scale-[1.03] border-[var(--accent)] font-semibold" : "border-[var(--border)] text-[var(--muted)] opacity-60"
                }`}
                style={state === key ? { color: `var(--${key === "BULL" ? "positive" : key === "BEAR" ? "negative" : "neutral"})` } : undefined}
              >
                {t(ENUMS[key])}
              </div>
            ))}
          </div>
          {s.probabilities == null ? <p className="text-xs text-[var(--muted)]">{t("qm_hmm_fallback_note")}</p> : null}
        </>
      );
    }),
    simple("alpha", "qm_m_alpha", "qm_about_alpha", alpha, [
      { key: "alpha_composite", label: "lbl_alpha", hint: "qm_h_alpha", format: "spct2" },
      { key: "rs_10d", label: "qm_rs10", hint: "qm_h_rs", format: "spct" },
      { key: "rs_20d", label: "qm_rs20", hint: "qm_h_rs", format: "spct" },
      { key: "beta", label: "qm_beta", hint: "qm_h_beta", format: "num" },
      { key: "jensen_alpha_daily", label: "qm_jensen", hint: "qm_h_jensen", format: "spct3" },
    ], (s) => {
      const c = num(s.alpha_composite);
      return c == null ? null : (
        <Reading tone={c > 0 ? "positive" : c < 0 ? "negative" : "neutral"}>{t(c > 0 ? "qm_r_alpha_pos" : c < 0 ? "qm_r_alpha_neg" : "qm_r_alpha_flat")}</Reading>
      );
    }),
    simple("sr", "qm_m_sr", "qm_about_sr", sr, [
      { key: "support", label: "lbl_ho_tro", format: "price" },
      { key: "resistance", label: "lbl_khang_cu", format: "price" },
      { key: "support_levels", label: "qm_support_levels", format: "int" },
      { key: "resistance_levels", label: "qm_resistance_levels", format: "int" },
    ], (s) => {
      const sup = num(s.support);
      const res = num(s.resistance);
      if (price == null || (sup == null && res == null)) return null;
      return (
        <Reading tone="neutral">
          {[
            sup != null ? t("qm_r_sr_support", { v: formatSignedPct(sup / price - 1, 1) }) : null,
            res != null ? t("qm_r_sr_resistance", { v: formatSignedPct(res / price - 1, 1) }) : null,
          ]
            .filter(Boolean)
            .join(" ")}
        </Reading>
      );
    }),
    simple("trend", "qm_m_trend", "qm_about_trend", trend, [
      { key: "direction", label: "qm_direction", format: "enum" },
      { key: "efficiency_ratio_20", label: "lbl_er20", hint: "qm_h_er", format: "num" },
      { key: "slope_annualized_pct", label: "qm_slope_annual", hint: "qm_h_slope", format: "pctRaw" },
    ], (s) => {
      const er = num(s.efficiency_ratio_20);
      if (er == null) return null;
      return (
        <>
          <Gauge value={er} min={0} max={1} tone={er >= 0.3 ? "positive" : "neutral"} marks={[{ at: 0.3, label: "0,3" }]} leftLabel={t("qm_noisy")} rightLabel={t("qm_clean")} />
          <Reading tone={er >= 0.3 ? "positive" : "neutral"}>{t(er >= 0.3 ? "qm_r_trend_clean" : "qm_r_trend_noisy")}</Reading>
        </>
      );
    }),
    simple("flow", "qm_m_flow", "qm_about_flow", flow, [
      { key: "cmf_20", label: "lbl_cmf20", hint: "qm_h_cmf", format: "num3" },
    ], (s) => {
      const c = num(s.cmf_20);
      if (c == null) return null;
      const tone: Tone = c > 0.05 ? "positive" : c < -0.05 ? "negative" : "neutral";
      return (
        <>
          <Gauge value={c} min={-0.5} max={0.5} tone={tone} marks={[{ at: 0, label: "0" }]} leftLabel={t("qm_outflow")} rightLabel={t("qm_inflow")} />
          <Reading tone={tone}>{t(c > 0.05 ? "qm_r_flow_in" : c < -0.05 ? "qm_r_flow_out" : "qm_r_flow_flat")}</Reading>
        </>
      );
    }),
    simple("momentum_alpha", "qm_m_momentum", "qm_about_momentum", mom, [
      { key: "score", label: "lbl_diem", hint: "qm_h_mom_score", format: "num" },
      { key: "direction", label: "qm_direction", format: "dir" },
      { key: "proj_pct_10", label: "qm_proj_10", hint: "qm_h_proj", format: "spct" },
    ], (s) => {
      const v = num(s.score);
      if (v == null) return null;
      const tone: Tone = v > 0.1 ? "positive" : v < -0.1 ? "negative" : "neutral";
      return <Gauge value={v} min={-1} max={1} tone={tone} marks={[{ at: -0.1, label: "-0,1" }, { at: 0.1, label: "0,1" }]} leftLabel={t("qm_dir_down")} rightLabel={t("qm_dir_up")} />;
    }),
    simple("hurst", "qm_m_hurst", "qm_about_hurst", hurst, [
      { key: "hurst", label: "lbl_hurst", hint: "qm_h_hurst", format: "num" },
      { key: "regime", label: "qm_behavior", format: "enum" },
    ], (s) => {
      const h = num(s.hurst);
      if (h == null) return null;
      return (
        <>
          <Gauge value={h} min={0} max={1} marks={[{ at: 0.45, label: "0,45" }, { at: 0.55, label: "0,55" }]} leftLabel={t("qm_hurst_mean_reverting")} rightLabel={t("qm_hurst_persistent")} />
          <Reading tone="neutral">{t(h > 0.55 ? "qm_r_hurst_persistent" : h < 0.45 ? "qm_r_hurst_mr" : "qm_r_hurst_random")}</Reading>
        </>
      );
    }),
    simple("mean_reversion", "qm_m_mean_reversion", "qm_about_mean_reversion", mr, [
      { key: "z_vs_ma20_atr", label: "qm_z_ma20", hint: "qm_h_z_ma20", format: "num" },
      { key: "direction", label: "qm_direction", format: "dir" },
      { key: "proj_pct_10", label: "qm_proj_10", hint: "qm_h_proj", format: "spct" },
    ], (s) => {
      const z = num(s.z_vs_ma20_atr);
      if (z == null) return null;
      return (
        <>
          <Gauge value={z} min={-3} max={3} tone={Math.abs(z) > 1.5 ? "neutral" : "positive"} marks={[{ at: -1.5, label: "-1,5" }, { at: 0, label: "MA20" }, { at: 1.5, label: "+1,5" }]} />
          <Reading tone="neutral">{t(z > 1.5 ? "qm_r_mr_high" : z < -1.5 ? "qm_r_mr_low" : "qm_r_mr_mid")}</Reading>
        </>
      );
    }),
    {
      id: "agreement",
      title: "qm_m_agreement",
      about: "qm_about_agreement",
      available: !unavailable(agreement),
      body: () => {
        const voters = Array.isArray(agreement.voters) ? agreement.voters.map(obj) : [];
        const timing = typeof agreement.timing === "string" ? agreement.timing : null;
        return (
          <div className="grid gap-5">
            {timing ? (
              <Reading tone={timing === "READY" ? "positive" : timing === "WATCH" ? "neutral" : "negative"}>
                {t(timing === "READY" ? "qm_r_timing_ready" : timing === "WATCH" ? "qm_r_timing_watch" : "qm_r_timing_blocked")}
              </Reading>
            ) : null}
            {voters.length > 0 ? (
              <div className="data-table">
                <table>
                  <thead>
                    <tr>
                      <th>{t("qm_model")}</th>
                      <th>{t("qm_weight")}</th>
                      <th>{t("qm_direction")}</th>
                      <th>{t("qm_proj_10")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {voters.map((v) => {
                      const off = v.available === false;
                      const name = typeof v.model === "string" ? VOTERS[v.model] : undefined;
                      return (
                        <tr key={String(v.model)} className={off ? "opacity-60" : undefined}>
                          <td>{name ? t(name) : "-"}</td>
                          <td className="font-mono">{off ? t("qm_voter_off") : formatNumber(num(v.weight), 2)}</td>
                          <td>{off ? "-" : formatValue(v.direction, "dir", t)}</td>
                          <td className="font-mono">{formatSignedPct(num(v.forecast_ret), 1)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : null}
            <FieldGrid
              source={agreement}
              fields={[
                { key: "forecast_ret", label: "qm_forecast_gross", hint: "qm_h_forecast_gross", format: "spct" },
                { key: "net_forecast_ret", label: "qm_forecast_net", hint: "ky_vong_n_phien_hint", format: "spct" },
                { key: "direction", label: "qm_direction", format: "dir" },
                { key: "active_models", label: "qm_active_models", format: "int" },
                { key: "coverage", label: "qm_coverage", hint: "qm_h_coverage", format: "pct" },
                { key: "agreement", label: "qm_agreement", hint: "qm_h_agreement", format: "pct" },
                { key: "support", label: "qm_support", hint: "qm_h_support", format: "pct" },
                { key: "signal_strong", label: "qm_signal_strong", format: "bool" },
                { key: "timing", label: "qm_timing", format: "enum" },
              ]}
            />
          </div>
        );
      },
    },
    simple("simulation", "qm_m_simulation", "qm_about_simulation", sim, [
      { key: "lock_risk_prob_loss_gt_3pct", label: "rui_ro_lo_tren_3", hint: "qm_h_lock_risk", format: "pct" },
      { key: "return_p05", label: "qm_p05", format: "spct" },
      { key: "return_p50", label: "qm_p50", format: "spct" },
      { key: "return_p95", label: "qm_p95", format: "spct" },
      { key: "horizon_sessions", label: "qm_horizon", format: "int" },
      { key: "sims", label: "qm_sims", format: "int" },
      { key: "vol_daily", label: "qm_vol_daily", format: "pct2" },
      { key: "drift_daily_shrunk", label: "qm_drift", hint: "qm_h_drift", format: "spct3" },
      { key: "price_limit_pct", label: "qm_price_limit", format: "pct" },
      { key: "innovations", label: "qm_innovations", hint: "qm_h_innovations", format: "enum" },
    ], (s) => {
      const p05 = num(s.return_p05);
      const p50 = num(s.return_p50);
      const p95 = num(s.return_p95);
      const lock = num(s.lock_risk_prob_loss_gt_3pct);
      const rows: BarRow[] = [
        ["p05", "qm_p05", p05],
        ["p50", "qm_p50", p50],
        ["p95", "qm_p95", p95],
      ].flatMap(([key, label, v]) =>
        v == null ? [] : [{ key: key as string, label: (label as string).slice(3).toUpperCase().replace("P0", "P"), value: v as number, text: formatSignedPct(v as number, 1), tone: (v as number) >= 0 ? ("positive" as const) : ("negative" as const) }],
      );
      const extent = Math.max(0.05, ...rows.map((r) => Math.abs(r.value))) * 1.1;
      return (
        <>
          {rows.length > 0 ? <BarList rows={rows} min={-extent} max={extent} /> : null}
          {lock != null ? (
            <Reading tone={lock >= 0.35 ? "negative" : lock >= 0.2 ? "neutral" : "positive"}>{t("qm_r_lock", { v: formatPct(lock, 0) })}</Reading>
          ) : null}
        </>
      );
    }),
    {
      id: "market",
      title: "qm_m_market",
      about: "boi_canh_vnindex_hint",
      available: typeof idx.regime === "string" && idx.regime !== "UNKNOWN",
      body: () => (
        <FieldGrid
          source={idx}
          fields={[
            { key: "regime", label: "qm_market_state", format: "enum" },
            { key: "ret_1d", label: "qm_ret_1d", format: "spct" },
            { key: "ret_5d", label: "qm_ret_5d", format: "spct" },
            { key: "ret_20d", label: "qm_ret_20d", format: "spct" },
            { key: "ma20", label: "qm_ma20", format: "num1" },
            { key: "ma50", label: "qm_ma50", format: "num1" },
          ]}
        />
      ),
    },
    {
      id: "cost",
      title: "qm_m_cost",
      about: "qm_about_cost",
      available: num(cost.roundtrip_bps) != null,
      body: () => {
        const c = num(cost.commission_bps_per_side) ?? 0;
        const tax = num(cost.sell_tax_bps) ?? 0;
        const slip = num(cost.slippage_bps_per_side) ?? 0;
        return (
          <div className="grid gap-5">
            <StackBar
              parts={[
                { key: "commission", label: t("qm_commission_x2"), value: c * 2, text: formatPct((c * 2) / 10000, 2), tone: "accent" },
                { key: "tax", label: t("qm_sell_tax"), value: tax, text: formatPct(tax / 10000, 2), tone: "neutral" },
                { key: "slip", label: t("qm_slippage_x2"), value: slip * 2, text: formatPct((slip * 2) / 10000, 2), tone: "negative" },
              ]}
            />
            <FieldGrid
              source={cost}
              fields={[
                { key: "roundtrip_bps", label: "qm_roundtrip", hint: "qm_h_roundtrip", format: "bps" },
                { key: "commission_bps_per_side", label: "qm_commission", format: "bps" },
                { key: "sell_tax_bps", label: "qm_sell_tax", format: "bps" },
                { key: "slippage_bps_per_side", label: "qm_slippage", hint: "qm_h_slippage", format: "bps" },
                { key: "min_net_forecast", label: "qm_min_net_forecast", hint: "qm_h_min_net", format: "pct" },
              ]}
            />
          </div>
        );
      },
    },
    {
      id: "plan",
      title: "qm_m_plan",
      about: "qm_about_plan",
      available: Object.keys(plan).length > 0,
      body: () => (
        <div className="grid gap-5">
          <Reading tone={plan.valid ? "positive" : "neutral"}>{t(plan.valid ? "qm_r_plan_valid" : "qm_r_plan_invalid")}</Reading>
          <FieldGrid
            source={plan}
            fields={[
              { key: "entry", label: "qm_entry", format: "price" },
              { key: "stop_loss", label: "qm_stop", format: "price" },
              { key: "take_profit", label: "qm_target", format: "price" },
              { key: "stop_pct", label: "qm_stop_pct", format: "spct" },
              { key: "target_pct", label: "qm_target_pct", format: "spct" },
              { key: "reward_risk", label: "ty_le_lai_lo", format: "num" },
              { key: "atr14", label: "qm_atr14", hint: "qm_h_atr", format: "price" },
              { key: "stop_atr_multiple", label: "qm_stop_atr", format: "num1" },
              { key: "target_atr_multiple", label: "qm_target_atr", format: "num1" },
              { key: "expectancy_atr", label: "qm_expectancy", hint: "qm_h_expectancy", format: "num3" },
              { key: "cost_atr", label: "qm_cost_atr", format: "num3" },
              { key: "expectancy_net_atr", label: "qm_expectancy_net", format: "num3" },
              { key: "quantity_shares", label: "khoi_luong_tham_khao", format: "int" },
              { key: "position_value_vnd", label: "qm_position_value", format: "vnd" },
              { key: "risk_vnd", label: "rui_ro_toi_da", format: "vnd" },
              { key: "account_size_vnd", label: "qm_account_size", format: "vnd" },
              { key: "max_position_risk_pct", label: "qm_max_risk_pct", format: "pct" },
              { key: "settlement", label: "qm_settlement", format: "text" },
              { key: "min_hold_sessions", label: "qm_min_hold", format: "int" },
            ]}
          />
        </div>
      ),
    },
    simple("liquidity", "qm_m_liquidity", "qm_about_liquidity", { ...liq, tier: typeof liq.tier === "string" ? t("hang_x", { tier: liq.tier }) : undefined }, [
      { key: "tier", label: "thanh_khoan", hint: "thanh_khoan_hint", format: "text" },
      { key: "adv20_vnd", label: "qm_adv20", format: "vnd" },
      { key: "slippage_bps_per_side", label: "qm_slippage", hint: "qm_h_slippage", format: "bps" },
      { key: "meets_min_adv20", label: "qm_meets_min_adv", format: "bool" },
    ], (s) => {
      const ok = s.meets_min_adv20;
      return typeof ok === "boolean" ? <Reading tone={ok ? "positive" : "negative"}>{t(ok ? "qm_r_liq_ok" : "qm_r_liq_low")}</Reading> : null;
    }),
    {
      id: "data",
      title: "qm_m_data",
      about: "qm_about_data",
      available: Object.keys(dq).length > 0,
      body: () => {
        const deductions = Array.isArray(dq.deductions) ? dq.deductions.map(obj) : [];
        const score = num(dq.score);
        return (
          <div className="grid gap-5">
            {score != null ? (
              <Gauge value={score} min={0} max={100} tone={score >= 80 ? "positive" : score >= 60 ? "neutral" : "negative"} marks={[{ at: 60, label: "60" }]} leftLabel={t("qm_dq_score")} rightLabel={`${formatNumber(score, 0)}/100`} />
            ) : null}
            <FieldGrid
              source={dq}
              fields={[
                { key: "status", label: "qm_dq_status", format: "enum" },
                { key: "sessions", label: "qm_sessions", format: "int" },
                { key: "hard_fail", label: "qm_hard_fail", format: "bool" },
              ]}
            />
            {deductions.length > 0 ? (
              <ul className="grid gap-1.5 text-sm">
                {deductions.map((d, i) => {
                  const key = typeof d.code === "string" ? DATA_ISSUES[d.code] : undefined;
                  return (
                    <li key={i} className="flex justify-between gap-3 border-b border-[var(--border)] py-1.5">
                      <span>{key ? t(key) : t("qm_other_issue")}</span>
                      <span className="font-mono text-[var(--negative)]">-{formatNumber(num(d.points), 1)}</span>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="text-sm text-[var(--muted)]">{t("qm_no_deductions")}</p>
            )}
          </div>
        );
      },
    },
    {
      id: "score",
      title: "qm_m_score",
      about: "qm_about_score",
      available: num(final.score) != null,
      body: () => {
        const factors = obj(final.factors);
        const weights = obj(final.weights);
        const rows: BarRow[] = Object.keys(SCORE_FACTORS).flatMap((key) => {
          const v = num(factors[key]);
          if (v == null) return [];
          const w = num(weights[key]);
          return [{
            key,
            label: t(SCORE_FACTORS[key]),
            note: w != null ? `×${formatPct(w, 0)}` : undefined,
            value: v,
            text: formatNumber(v, 0),
            tone: v >= 65 ? ("positive" as const) : v >= 40 ? ("neutral" as const) : ("negative" as const),
          }];
        });
        const groups = report.scoring?.groups ?? {};
        const multiplier = num(final.regime_multiplier);
        return (
          <div className="grid gap-5">
            <BarList rows={rows} max={100} />
            <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-2 xl:grid-cols-3">
              <div className="flex justify-between gap-3 border-b border-[var(--border)] py-2 text-sm">
                <dt className="text-[var(--muted)]">{t("diem_quant")}</dt>
                <dd className="font-mono">{formatNumber(num(final.score), 1)}</dd>
              </div>
              {multiplier != null ? (
                <div className="flex justify-between gap-3 border-b border-[var(--border)] py-2 text-sm">
                  <dt className="flex items-center gap-1 text-[var(--muted)]">
                    {t("qm_regime_multiplier")}
                    <TermHint label={t("qm_regime_multiplier")}>{t("qm_h_regime_multiplier")}</TermHint>
                  </dt>
                  <dd className="font-mono">×{formatNumber(multiplier, 2)}</dd>
                </div>
              ) : null}
            </dl>
            {Object.keys(groups).length > 0 ? (
              <div>
                <h4 className="mb-2 text-sm font-medium">{t("cham_diem_21_tieu_chi")}</h4>
                <BarList
                  max={7}
                  rows={Object.entries(groups).map(([group, summary]) => ({
                    key: group,
                    label: GROUP_LABELS[group] ? t(GROUP_LABELS[group]) : group,
                    value: summary.true_count ?? 0,
                    text: `${summary.true_count ?? "-"}/7`,
                  }))}
                />
              </div>
            ) : null}
          </div>
        );
      },
    },
  ];
}

