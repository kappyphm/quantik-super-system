// Run: pnpm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { buildFirstScreen, floorScore, NOT_PROVEN, weekdaysSince } from "../src/design-quant/lib/quant-first-screen.ts";
import { widenedCone } from "../src/design-quant/lib/widened-cone.ts";

const TODAY = new Date("2026-12-24T03:00:00Z");

function report(over = {}) {
  const { deep, ...rest } = over;
  return {
    symbol: "FPT",
    last_session: "2026-12-23",
    ...rest,
    deep: {
      policy: "absolute-deep-2",
      final_score: { score: 60.77, regime_multiplier: 1.08, factors: { lock_safety: 45.4, trend_quality: 28.77, liquidity: 100 }, weights: { lock_safety: 0.25, trend_quality: 0.15, liquidity: 0.12 } },
      action: { action: "WATCH", reason_codes: ["SCORE_BELOW_80"] },
      agreement: { net_forecast_ret: -0.018, timing: "BLOCKED" },
      index_regime: { regime: "BULL", ret_1d: 0.005, ret_5d: 0.02, ret_20d: 0.023 },
      simulation_risk: { available: true, horizon_sessions: 10, lock_risk_prob_loss_gt_3pct: 0.273, return_p05: -0.1056, price_limit_pct: 0.07 },
      liquidity: { meets_min_adv20: true },
      data_quality: { status: "PASS", deductions: [] },
      trade_plan: { valid: true },
      modules: { stats: { max_drawdown: -0.393 } },
      component_errors: {},
      ...deep,
    },
  };
}
const text = (view) => JSON.stringify(view);

test("WATCH: conclusion, risks and the three conditions", () => {
  const v = buildFirstScreen(report(), TODAY);
  assert.equal(v.title, "Mô hình: theo dõi");
  assert.ok(v.lines.includes(NOT_PROVEN));
  assert.equal(v.score, 60.7);
  assert.deepEqual(v.risks.map((r) => r.value), ["27,3%", "−10,6%", "−39,3%"]);
  assert.deepEqual(v.change.items.map((i) => i.met), [false, true, true]);
  assert.equal(v.why.items[0], "Rủi ro giảm giá sau 10 phiên: mất 13,7 điểm");
  assert.deepEqual(v.alerts, []);
});

test("a score just under a threshold is not rounded up to it", () => {
  assert.equal(floorScore(79.96), 79.9);
  assert.equal(floorScore(80), 80);
  const v = buildFirstScreen(report({ deep: { final_score: { score: 79.96 } } }), TODAY);
  assert.equal(v.score, 79.9);
  assert.equal(v.change.items[0].met, false);
});

test("an invalid plan says why", () => {
  const v = buildFirstScreen(report({ deep: { trade_plan: { valid: false, reason: "NON_POSITIVE_NET_EXPECTANCY" } } }), TODAY);
  assert.equal(v.change.items[2].met, false);
  assert.equal(v.change.items[2].note, "Không có kỳ vọng dương sau chi phí trong mô phỏng.");
});

test("BUY_NOW states what is not proven and warns on a non-positive forecast", () => {
  const v = buildFirstScreen(report({ deep: { action: { action: "BUY_NOW" }, final_score: { score: 84 } } }), TODAY);
  assert.match(v.lines.join(" "), /Chưa chứng minh được nhóm này tốt hơn thị trường/);
  assert.match(v.lines.join(" "), /Không phải khuyến nghị mua/);
  assert.match(v.lines.join(" "), /Dự báo sau chi phí không dương/);
  assert.match(v.change.text, /Điểm dưới 80/);
});

test("AVOID blocked under 50 lists the timing condition", () => {
  const v = buildFirstScreen(report({ deep: { action: { action: "AVOID" }, final_score: { score: 42 } } }), TODAY);
  assert.equal(v.title, "Mô hình: điểm thấp");
  assert.deepEqual(v.change.items.map((i) => i.met), [true, false]);
});

test("missing simulation is stated, never replaced", () => {
  const v = buildFirstScreen(report({ deep: { simulation_risk: { available: false } } }), TODAY);
  assert.match(text(v.risks), /Chưa tính được rủi ro mô phỏng/);
});

test("failed components hide the score breakdown", () => {
  const v = buildFirstScreen(report({ deep: { component_errors: { garch: "X" } } }), TODAY);
  assert.equal(v.why, null);
  assert.match(text(v.alerts), /Một số phép tính không chạy được/);
});

test("another scoring policy drops the thresholds", () => {
  const v = buildFirstScreen(report({ deep: { policy: "other" } }), TODAY);
  assert.equal(v.marks, false);
  assert.equal(v.change, null);
});

test("age counts weekdays in Vietnam time", () => {
  assert.equal(weekdaysSince("2026-12-23", new Date("2026-12-23T16:00:00Z")), 0); // 23:00 the same day
  assert.equal(weekdaysSince("2026-12-23", new Date("2026-12-23T18:00:00Z")), 1); // 01:00 the next day
  assert.equal(weekdaysSince("2026-12-18", new Date("2026-12-21T03:00:00Z")), 1); // Friday to Monday
  assert.match(text(buildFirstScreen(report({ last_session: "2026-12-14" }), TODAY).alerts), /cũ hơn 5 ngày/);
  assert.match(text(buildFirstScreen(report({ last_session: "2026-12-01" }), TODAY).alerts), /có thể đã qua/);
});

test("no win probability and no position advice reach the first screen", () => {
  const v = text(buildFirstScreen(report({ deep: { simulation_risk: { ...report().deep.simulation_risk, prob_up: 0.777 }, trade_plan: { valid: true, kelly_fraction: 0.25, quantity_shares: 600 } } }), TODAY));
  assert.doesNotMatch(v, /77,7|Kelly|600/);
});

test("the widened cone ends on the published band and respects the daily limit", () => {
  const cone = [
    { session: 1, p05: -0.065, p25: -0.02, p50: 0, p75: 0.02, p95: 0.065 },
    { session: 10, p05: -0.08, p25: -0.03, p50: 0.001, p75: 0.03, p95: 0.09 },
  ];
  const out = widenedCone(cone, { band_scale: 1.28, price_limit_pct: 0.07, horizon_sessions: 10, return_p05: -0.1056, return_p50: 0.0015, return_p95: 0.124 });
  assert.ok(out[0].p05 >= -0.0700001 && out[0].p95 <= 0.0700001);
  assert.equal(out[1].p05, -0.1056);
  // The factor was validated for the outer band only.
  assert.deepEqual([out[0].p25, out[0].p75, out[1].p25, out[1].p75], [-0.02, 0.02, -0.03, 0.03]);
  assert.equal(out[1].p95, 0.124);
  for (const r of out) assert.ok(r.p05 <= r.p25 && r.p25 <= r.p50 && r.p50 <= r.p75 && r.p75 <= r.p95);
  assert.deepEqual(widenedCone(undefined, {}), []);
});
