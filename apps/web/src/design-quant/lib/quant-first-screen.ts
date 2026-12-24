import type { AnalysisReport } from "@/lib/api";

/*
 * Content of the first screen of a Quant report: the conclusion, the risks to read
 * first and what would change the conclusion. Pure function of the payload and the
 * current date, no runtime imports, so it runs under `node --test`.
 */

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Action thresholds below belong to this scoring policy; a new policy needs a new entry. */
const KNOWN_POLICY = "absolute-deep-2";
export const SCORE_LOW = 35;
export const SCORE_HIGH = 80;

export type Tone = "positive" | "negative" | "neutral";
export type FirstScreen = {
  session: string | null;
  alerts: string[];
  title: string;
  tone: Tone;
  lines: string[];
  /** Rounded down, so a score just under a threshold never reads as if it reached it. */
  score: number | null;
  marks: boolean;
  risks: { value: string | null; text: string }[];
  change: { title: string; items: { met: boolean; text: string; note?: string }[]; text?: string } | null;
  why: { title: string; items: string[] } | null;
  footnotes: string[];
};

export const NOT_PROVEN = "Chưa chứng minh được tốt hơn thị trường.";

const VERDICTS: Record<string, { title: string; tone: Tone; lines: string[] }> = {
  BUY_NOW: {
    title: "Mô hình: tín hiệu tích cực",
    tone: "positive",
    lines: ["Đủ ba điều kiện của mô hình. Chưa chứng minh được nhóm này tốt hơn thị trường.", "Không phải khuyến nghị mua."],
  },
  WATCH: { title: "Mô hình: theo dõi", tone: "neutral", lines: ["Chưa đủ điều kiện của mô hình.", NOT_PROVEN] },
  AVOID: { title: "Mô hình: điểm thấp", tone: "negative", lines: ["Chưa đủ điều kiện của mô hình.", NOT_PROVEN] },
};

const REGIMES: Record<string, string> = {
  BULL: "Tăng",
  NEUTRAL: "Trung tính",
  WEAK: "Yếu",
  BEAR: "Giảm",
  CRISIS: "Biến động mạnh",
  UNKNOWN: "Chưa xác định",
};

const PLAN_NOTES: Record<string, string> = {
  NON_POSITIVE_NET_EXPECTANCY: "Không có kỳ vọng dương sau chi phí trong mô phỏng.",
  SIZE_BELOW_BOARD_LOT: "Với vốn tham chiếu 500 triệu đồng, khối lượng nhỏ hơn một lô.",
  ATR_UNAVAILABLE: "Chưa đo được biên độ dao động.",
  SIMULATION_UNAVAILABLE: "Chưa có mô phỏng.",
};

const FACTORS: Record<string, string> = {
  lock_safety: "Rủi ro giảm giá sau 10 phiên",
  trend_quality: "Chất lượng xu hướng",
  liquidity: "Thanh khoản",
  forecast_ret: "Dự báo chiều giá",
  data_quality: "Chất lượng dữ liệu",
  alpha_composite: "Sức mạnh so với VNINDEX",
  cmf: "Dòng tiền",
  hmm_regime: "Trạng thái xu hướng",
  vol_regime: "Trạng thái biến động",
  sharpe: "Sharpe",
  forecast_conf: "Mức ủng hộ của các mô hình",
  distribution_quality: "Dạng phân phối",
};

const DATA_ISSUES: Record<string, string> = {
  STALE_DATA: "Dữ liệu chưa cập nhật phiên gần nhất.",
  MISSING_SESSIONS: "Thiếu một số phiên giao dịch.",
  SHORT_HISTORY: "Lịch sử giá ngắn.",
  INSUFFICIENT_HISTORY: "Lịch sử giá ngắn.",
  ZERO_VOLUME: "Có phiên không có khối lượng.",
  ZERO_VOLUME_RATIO: "Có phiên không có khối lượng.",
};

const decimal = (v: number, digits: number): string =>
  (Object.is(Number(v.toFixed(digits)), -0) ? 0 : Number(v.toFixed(digits)))
    .toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits })
    .replace("-", "−");
const percent = (v: number): string => `${decimal(v * 100, 1)}%`;

/** 79.96 → 79.9: a score is shown rounded down. */
export const floorScore = (v: number): number => Math.floor(v * 10 + 1e-6) / 10;
export const scoreText = (v: number): string => decimal(floorScore(v), 1);

/** Monday to Friday days after `session` up to `today`; exchange holidays are not known here. */
export function weekdaysSince(session: string, today: Date): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(session);
  if (!m) return null;
  // Compared as calendar dates in Vietnam, where the session date belongs.
  const vn = new Date(today.getTime() + 7 * 3_600_000);
  const end = Date.UTC(vn.getUTCFullYear(), vn.getUTCMonth(), vn.getUTCDate());
  let day = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  let count = 0;
  while (day < end && count < 400) {
    day += 86_400_000;
    const weekday = new Date(day).getUTCDay();
    if (weekday !== 0 && weekday !== 6) count += 1;
  }
  return count;
}

export function buildFirstScreen(report: AnalysisReport, today: Date): FirstScreen {
  const deep = obj(report.deep);
  const final = obj(deep.final_score), sim = obj(deep.simulation_risk), plan = obj(deep.trade_plan);
  const index = obj(deep.index_regime), agreement = obj(deep.agreement), quality = obj(deep.data_quality);
  const stats = obj(obj(deep.modules).stats);
  const errors = Object.keys(obj(deep.component_errors));
  const code = String(obj(deep.action).action ?? "");
  const verdict = VERDICTS[code] ?? { title: "Chưa có kết luận", tone: "neutral" as Tone, lines: [] };
  const known = deep.policy === KNOWN_POLICY;
  const rawScore = num(final.score);
  const score = rawScore == null ? null : floorScore(rawScore);
  const now = score == null ? "chưa có" : decimal(score, 1);
  const horizon = num(sim.horizon_sessions) ?? 10;
  const regime = String(index.regime ?? "UNKNOWN");
  const simulated = sim.available !== false;

  const alerts: string[] = [];
  const age = report.last_session ? weekdaysSince(report.last_session, today) : null;
  if (age != null && age > horizon) alerts.push(`Khung ${horizon} phiên của báo cáo này có thể đã qua.`);
  else if (age != null && age > 5) alerts.push("Dữ liệu đã cũ hơn 5 ngày làm việc.");
  if (quality.status === "FAIL") alerts.push("Dữ liệu không đạt kiểm tra chất lượng.");
  const deductions = Array.isArray(quality.deductions) ? quality.deductions.map((d) => String(obj(d).code)) : [];
  // The age alert already covers a stale report.
  const issues = deductions.filter((c) => c !== "STALE_DATA" || alerts.length === 0).map((c) => DATA_ISSUES[c] ?? "Có nến giá bất thường.");
  alerts.push(...new Set(issues));
  if (errors.length) alerts.push("Một số phép tính không chạy được. Điểm có thể dùng giá trị thay thế cho phần thiếu.");

  const lines = [...verdict.lines];
  const net = num(agreement.net_forecast_ret);
  if (code === "BUY_NOW" && net != null && net <= 0) lines.push("Dự báo sau chi phí không dương. Dự báo này chưa chứng minh được khả năng đoán chiều giá.");

  const risks: FirstScreen["risks"] = [];
  if (obj(deep.liquidity).meets_min_adv20 === false) risks.push({ value: null, text: "Thanh khoản thấp, có thể khó bán đúng giá" });
  const r1 = num(index.ret_1d), r5 = num(index.ret_5d), r20 = num(index.ret_20d);
  if (regime === "CRISIS" && r1 != null && r5 != null) risks.push({ value: null, text: `VNINDEX biến động mạnh: 1 phiên ${percent(r1)}, 5 phiên ${percent(r5)}` });
  if (regime === "BEAR" && r20 != null) risks.push({ value: percent(r20), text: "mức thay đổi của VNINDEX trong 20 phiên" });
  const loss = simulated ? num(sim.lock_risk_prob_loss_gt_3pct) : null, low = simulated ? num(sim.return_p05) : null;
  if (loss != null) risks.push({ value: percent(loss), text: `kịch bản mô phỏng có giá giảm hơn 3% sau ${horizon} phiên, chưa tính phí` });
  if (low != null) risks.push({ value: percent(low), text: `cận dưới của dải dự báo ${horizon} phiên${low < 0 ? ". Giá vẫn có thể giảm sâu hơn" : ""}` });
  if (loss == null && low == null) risks.push({ value: null, text: "Chưa tính được rủi ro mô phỏng. Không có nghĩa là không có rủi ro" });
  const drawdown = num(stats.max_drawdown);
  if (drawdown != null && drawdown < 0) risks.push({ value: percent(drawdown), text: "mức giảm sâu nhất từ đỉnh trong dữ liệu đã dùng" });

  let change: FirstScreen["change"] = null;
  if (known && code === "WATCH") {
    const valid = plan.valid === true;
    change = {
      title: "Để thành tín hiệu tích cực cần đủ ba điều",
      items: [
        { met: rawScore != null && rawScore >= SCORE_HIGH, text: `Điểm từ ${SCORE_HIGH} trở lên (hiện ${now})` },
        { met: ["BULL", "NEUTRAL", "WEAK"].includes(regime), text: `VNINDEX không ở trạng thái Giảm, Biến động mạnh hay Chưa xác định (hiện: ${REGIMES[regime] ?? "Chưa xác định"})` },
        { met: valid, text: "Kế hoạch giá hợp lệ trong mô phỏng", note: valid ? undefined : PLAN_NOTES[String(plan.reason ?? "")] },
      ],
    };
  } else if (known && code === "AVOID") {
    const items = [{ met: rawScore != null && rawScore >= SCORE_LOW, text: `Điểm từ ${SCORE_LOW} trở lên (hiện ${now})` }];
    if (agreement.timing === "BLOCKED" && rawScore != null && rawScore < 50) {
      items.push({ met: false, text: "Mô hình thấy hướng tăng và bối cảnh thị trường cho phép, hoặc điểm từ 50" });
    }
    change = { title: "Để ra khỏi nhóm điểm thấp", items };
  } else if (known && code === "BUY_NOW") {
    change = { title: "Khi nào kết luận đổi", items: [], text: `Điểm dưới ${SCORE_HIGH}, VNINDEX chuyển sang Giảm, Biến động mạnh hay Chưa xác định, hoặc kế hoạch giá không hợp lệ.` };
  }

  const factors = obj(final.factors), weights = obj(final.weights);
  const lost = Object.keys(FACTORS)
    .flatMap((id) => {
      const f = num(factors[id]), w = num(weights[id]);
      return f == null || w == null ? [] : [{ id, points: w * (100 - f) }];
    })
    .filter((x) => x.points >= 0.5)
    .sort((a, b) => b.points - a.points)
    .slice(0, 3);
  const multiplier = num(final.regime_multiplier);
  const why =
    known && !errors.length && score != null && lost.length
      ? {
          title: `Vì sao ${now} điểm`,
          items: [
            ...lost.map((x) => `${FACTORS[x.id]}: mất ${decimal(x.points, 1)} điểm`),
            ...(multiplier != null && multiplier !== 1 ? [`Bối cảnh VNINDEX: nhân điểm với ${decimal(multiplier, 2)}`] : []),
          ],
        }
      : null;

  const limit = num(sim.price_limit_pct);
  return {
    session: report.last_session ?? null,
    alerts,
    title: verdict.title,
    tone: verdict.tone,
    lines,
    score,
    marks: known,
    risks,
    change,
    why,
    footnotes: [
      "Điểm số và dự báo không phải xác suất thắng.",
      ...(limit === 0.07 ? ["Mô phỏng dùng biên độ HOSE 7%. Mã HNX, UPCOM có thể biến động mạnh hơn."] : []),
      ...(known ? [] : ["Báo cáo theo phiên bản mô hình khác, nên không nêu điều kiện đổi kết luận."]),
    ],
  };
}
