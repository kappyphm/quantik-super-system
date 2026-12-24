// Run: pnpm test. Path aliases are resolved here because the report model imports "@/…".
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { existsSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const SRC = fileURLToPath(new URL("../src/", import.meta.url));
const pick = (base) => [base, `${base}.ts`, `${base}.tsx`, `${base}/index.ts`].find((p) => /\.tsx?$/.test(p) && existsSync(p));
registerHooks({
  resolve(specifier, context, next) {
    if (specifier.startsWith("@/")) return next(pathToFileURL(pick(SRC + specifier.slice(2))).href, context);
    if (specifier.startsWith(".") && context.parentURL?.startsWith(pathToFileURL(SRC).href)) {
      const found = pick(fileURLToPath(new URL(specifier, context.parentURL)));
      if (found) return next(pathToFileURL(found).href, context);
    }
    return next(specifier, context);
  },
});
const { buildFullReport } = await import("../src/full-report/model.ts");

const TITLES = ["Hiệu suất", "Phân phối", "ARIMA", "GARCH", "HMM", "Kỹ thuật", "Alpha", "Thị trường & ngành", "Đồng thuận", "Monte Carlo", "Chi phí", "Kế hoạch vị thế", "Thanh khoản", "Dữ liệu", "Quyết định", "Nhận định"];
const factors = { sharpe: 32, forecast_ret: 43, forecast_conf: 50, cmf: 61, trend_quality: 29, alpha_composite: 30, hmm_regime: 50, lock_safety: 45, vol_regime: 77, distribution_quality: 100, liquidity: 100, data_quality: 100 };
const weights = Object.fromEntries(Object.keys(factors).map((id) => [id, 1 / 12]));

function report(deep = {}) {
  return {
    symbol: "FPT", last_session: "2026-12-23", generated_at: "2026-12-24T02:00:00Z", bars_count: 420,
    deep: {
      policy: "absolute-deep-2",
      modules: {
        stats: { available: true, sharpe: -0.03, max_drawdown: -0.393, std_daily: 0.017 }, dist: { available: true, skew: 0.17, excess_kurtosis: 0.28, reject_count: 0 },
        vol: { available: true, vol_10: 0.27, vol_20: 0.3, vol_60: 0.27, vol_ratio: 1 }, ac: { available: true, autocorr: { lag_1: 0.01, lag_2: -0.02 } },
        arima: { available: true, order: [1, 0, 0], coefficients: [0.0001, -0.001], aic: -3383.9, bic: -3375.8, adf_p: 0, next_return_forecast: 0.0002, forecast_path: [0.0002, 0.0004] },
        garch: { available: true, alpha: 0.03, beta: 0.7, persistence: 0.73, omega: 8e-5, conditional_vol_annualized: 0.27, conditional_vol_daily: 0.017, half_life: 2.2, vol_forecast_path: [0.017, 0.0171] },
        hmm: { available: true, state: "SIDEWAY", probabilities: null }, trend: { available: true, efficiency_ratio_20: 0.11, direction: "DOWN", r_squared: 0.16, slope_annualized_pct: -25 },
        flow: { available: true, cmf_20: 0.07 }, sr: { available: true, support: 114746, resistance: 115951, support_levels: 10, resistance_levels: 12 },
        momentum_alpha: { available: true, score: -0.34, proj_pct_10: -0.013 }, hurst: { available: true, hurst: 0.57, regime: "PERSISTENT" }, mean_reversion: { available: true, z_vs_ma20_atr: -1.1, direction: 0 },
        alpha: { available: true, rs_10d: -0.03, rs_20d: -0.05, beta: -0.05, alpha_composite: -0.04, jensen_alpha_daily: 0.00001 },
      },
      index_regime: { regime: "BULL", ret_1d: 0.005, ret_5d: 0.02, ret_20d: 0.023, ma20: 1890, ma50: 1871 },
      agreement: { forecast_ret: -0.013, net_forecast_ret: -0.018, active_models: 1, agreement: 1, coverage: 0.5, support: 0.5, timing: "BLOCKED", voters: [{ model: "momentum", weight: 0.4, direction: -1, forecast_ret: -0.013 }] },
      simulation_risk: { available: true, horizon_sessions: 10, sims: 1000, return_p05: -0.1056, return_p50: 0.0015, return_p95: 0.124, lock_risk_prob_loss_gt_3pct: 0.273, prob_up: 0.777, price_limit_pct: 0.07, band_scale: 1.28 },
      cost: { roundtrip_bps: 48, commission_bps_per_side: 15, sell_tax_bps: 10, slippage_bps_per_side: 4 },
      trade_plan: { valid: true, entry: 115909, stop_loss: 113000, take_profit: 127300, tp1: 121600, tp2: 127300, stop_pct: -0.025, target_pct: 0.098, reward_risk: 3.92, atr14: 2860, stop_atr_multiple: 1, target_atr_multiple: 4, expectancy_net_atr: 0.0387, cost_atr: 0.19, quantity_shares: 600, position_value_vnd: 69545400, risk_vnd: 1745400, account_size_vnd: 500000000, kelly_fraction: 0.25, min_hold_sessions: 2 },
      liquidity: { adv20_vnd: 346e9, tier: "A", slippage_bps_per_side: 4, meets_min_adv20: true },
      data_quality: { score: 100, status: "PASS", deductions: [], sessions: 420 },
      final_score: { score: 60.77, rank: "THEO DÕI", factors, weights, regime_multiplier: 1.08 },
      action: { action: "WATCH", reason_codes: ["SCORE_BELOW_80"] },
      research: {}, component_errors: {},
      ...deep,
    },
  };
}
const modules = (r) => r.sections.filter((x) => x.no);
/** Everything a reader sees, charts included through their text label. */
const words = (r) => JSON.stringify(r, (key, value) => (typeof value === "function" ? undefined : value));
const radar = (r) => r.sections[0].blocks.find((b) => b.kind === "chart" && /Radar/.test(b.title));

test("sixteen modules in the order of the design, numbered 01 to 16", () => {
  const r = buildFullReport(report());
  assert.deepEqual(modules(r).map((m) => m.title), TITLES);
  assert.deepEqual(modules(r).map((m) => m.no), TITLES.map((_, i) => String(i + 1).padStart(2, "0")));
  const table = r.sections[0].blocks.findLast((b) => b.kind === "table");
  assert.equal(table.rows.length, 16);
  for (const m of modules(r)) assert.ok(m.blocks.length >= 2, m.title);
});

test("the radar shows the twelve scoring factors", () => {
  const chart = radar(buildFullReport(report())).chart;
  assert.equal(chart.label.split("; ").length, 12);
  assert.match(chart.label, /Rủi ro giảm giá 45/);
  for (const width of [170, 220, 340, 511]) for (const shape of chart.draw(width)) if (shape.t === "text") assert.ok(shape.x >= 0 && shape.x <= width);
});

test("a factor without data is left open on the radar, not drawn at 50", () => {
  const base = report();
  const r = buildFullReport(report({ modules: { ...base.deep.modules, alpha: { available: false } }, component_errors: { alpha: "INDEX_UNAVAILABLE" } }));
  assert.match(radar(r).chart.label, /Sức mạnh tương đối thiếu dữ liệu/);
  assert.match(radar(r).note, /Để trống vì thiếu dữ liệu: sức mạnh tương đối/);
  assert.match(words(r), /mô hình tạm tính/);
});

test("mean reversion has one status in modules 07 and 09", () => {
  const vote = { model: "conditional_mean_reversion", weight: 0.1, direction: 0, forecast_ret: 0.004 };
  const base = report();
  const r = modules(buildFullReport(report({ agreement: { ...base.deep.agreement, active_models: 2, voters: [...base.deep.agreement.voters, vote] } })));
  assert.match(words(r[6]), /có tham gia dự báo chung/);
  assert.match(words(r[8]), /Hồi quy về trung bình/);
  assert.match(words(modules(buildFullReport(base))[6]), /không tham gia dự báo chung/);
});

test("a missing VN-Index and a short history are not passed off as normal", () => {
  assert.match(words(modules(buildFullReport(report({ index_regime: { regime: "UNKNOWN" } })))[14]), /thiếu VN-Index/);
  assert.doesNotMatch(words(buildFullReport({ ...report(), bars_count: 45 })), /mức bình quân 33%/);
});

test("a failed ARIMA or GARCH fit is stated even when its history chart remains", () => {
  const base = report();
  const r = modules(buildFullReport(report({ modules: { ...base.deep.modules, arima: { available: false }, garch: { available: false } }, component_errors: { arima: "INSUFFICIENT_HISTORY" } })));
  assert.match(words(r[2]), /Mô hình ARIMA không có kết quả trong lần phân tích này: lịch sử giá chưa đủ dài/);
  assert.match(words(r[3]), /Mô hình GARCH không có kết quả trong lần phân tích này\./);
  assert.doesNotMatch(words(modules(buildFullReport(base))), /không có kết quả trong lần phân tích này/);
});

test("an empty payload keeps sixteen modules and invents nothing", () => {
  const r = buildFullReport({ symbol: "XYZ", last_session: "2026-12-23", deep: { component_errors: { stats: "INSUFFICIENT_HISTORY" } } });
  assert.equal(modules(r).length, 16);
  assert.match(modules(r)[0].blocks[1].text, /lịch sử giá chưa đủ dài/);
  assert.doesNotMatch(words(r), /NaN|undefined|null/);
});

test("no win probability, Kelly, position size or after-fee expectancy while the model only watches", () => {
  assert.doesNotMatch(words(buildFullReport(report())), /77,7|Kelly|600 cp|0,04 ATR|Kỳ vọng sau phí/);
});

test("an invalid plan prints the reason and no price level", () => {
  const plan = modules(buildFullReport(report({ trade_plan: { valid: false, reason: "NON_POSITIVE_NET_EXPECTANCY", entry: 115909, stop_loss: 113000, take_profit: 127300 } })))[11];
  assert.match(words(plan), /không dương/);
  assert.doesNotMatch(words(plan), /113\.000|127\.300/);
});

test("position size appears with its reference capital once the conditions are met", () => {
  const r = words(buildFullReport(report({ action: { action: "BUY_NOW", reason_codes: ["SCORE_REGIME_PLAN_OK"] } })));
  assert.match(r, /600 cp/);
  assert.match(r, /không phải vốn của bạn/);
});

test("validation averages are not compared with an illiquid stock", () => {
  assert.match(words(buildFullReport(report())), /mẫu kiểm định/);
  const thin = words(buildFullReport(report({ liquidity: { adv20_vnd: 1e9, tier: "D", meets_min_adv20: false } })));
  assert.doesNotMatch(thin, /mức bình quân 33%/);
});

test("derived figures follow their formulas", async () => {
  const { breakEven, falls, shareBelow, normalCdf } = await import("../src/full-report/insight.ts");
  assert.ok(Math.abs(breakEven(1, 4, 0.2) - 0.24) < 1e-9);
  assert.ok(Math.abs(normalCdf(1.96) - 0.975) < 1e-3);
  assert.equal(shareBelow([{ lower: -0.1, upper: 0, probability: 0.4 }, { lower: 0, upper: 0.1, probability: 0.6 }], -0.05), 0.2);
  const f = falls([0, -0.1, -0.2, 0, -0.05].map((value, i) => ({ date: `2026-01-0${i + 1}`, value })));
  assert.deepEqual(f.map((x) => [x.depth, x.sessions, x.recovered]), [[-0.2, 2, true], [-0.05, 1, false]]);
});

test("surfaces stay inside their frame at every width and angle", () => {
  const charts = buildFullReport(report()).sections.flatMap((x) => x.blocks).filter((b) => b.kind === "chart" && b.chart.orbit).map((b) => b.chart);
  assert.ok(charts.length >= 3);
  for (const c of charts) for (const w of [170, 340, 511]) for (const yaw of [15, 38, 75]) for (const x of c.draw(w, yaw)) {
    if (x.t !== "face") continue;
    for (const [px, py] of x.pts) assert.ok(px >= 0 && px <= w && py >= 0 && py <= c.height(w), `${px},${py} at ${w}/${yaw}`);
  }
});

test("reasoning does not claim more than the payload supports", () => {
  const base = report(), sim = base.deep.simulation_risk;
  const normal = words(buildFullReport(base)), drift = words(buildFullReport(report({ simulation_risk: { ...sim, return_p50: 0.021 } })));
  assert.match(normal, /hai phía tăng và giảm khá cân/);
  assert.doesNotMatch(drift, /hai phía tăng và giảm khá cân/);
  assert.match(normal, /HMM dùng quy tắc MA20, MA50 thay thế/);
  const flat = words(buildFullReport(report({ modules: { ...base.deep.modules, trend: { available: false } } })));
  assert.doesNotMatch(flat, /Giá đi ngang, dòng tiền|khối lượng ủng hộ/);
});
