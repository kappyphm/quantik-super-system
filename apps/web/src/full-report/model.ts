import { CRITERIA } from "@/app/screener/evidence";
import type { AnalysisReport } from "@/lib/api";
import { DICTIONARY } from "@/lib/dictionary";
import { autocorrelation, cone, drawdownArea, factorBars, histogram, pctBars, priceLadder, regimeStrip, scoreScale, type Bin, type ConeRow, type Level } from "./charts";
import { DASH, capitalize, dateTime, day, isNum, num, pct, signedPct, vnd, vndShort } from "./format";
import type { Block, Cell, FullReport, Section, Tone } from "./types";

/*
 * Turns one analysis payload into the full report. Every figure is read from the
 * payload; the wording follows fixed rules, so the same payload gives the same
 * report on screen and in the PDF.
 */

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const rows = (v: unknown): Obj[] => (Array.isArray(v) ? v.map(obj) : []);
const n = (v: unknown): number | null => (isNum(v) ? v : null);
const s = (v: unknown): string => (typeof v === "string" ? v : "");

const VALIDATED_POLICY = "absolute-deep-2";
/** Average simulated chance of losing more than 3% across the validation sample. */
const TYPICAL_LOSS_PROB = 0.33;

const ACTIONS: Record<string, { text: string; tone: Tone }> = {
  BUY_NOW: { text: "Tín hiệu tích cực", tone: "positive" },
  WATCH: { text: "Theo dõi", tone: "neutral" },
  AVOID: { text: "Rủi ro cao", tone: "negative" },
};

const RANKS: Record<string, { text: string; tone: Tone }> = {
  "SWING BUY": { text: "Rất tích cực", tone: "positive" },
  "BUY & HOLD": { text: "Tích cực", tone: "positive" },
  "THEO DÕI": { text: "Trung tính", tone: "neutral" },
  "YẾU": { text: "Yếu", tone: "negative" },
  "TRÁNH": { text: "Tiêu cực", tone: "negative" },
};

const RANK_BANDS = [
  { from: 0, label: "Tiêu cực" },
  { from: 35, label: "Yếu" },
  { from: 50, label: "Trung tính" },
  { from: 65, label: "Tích cực" },
  { from: 80, label: "Rất tích cực" },
];

const REGIMES: Record<string, { text: string; tone: Tone }> = {
  BULL: { text: "Xu hướng tăng", tone: "positive" },
  NEUTRAL: { text: "Trung tính", tone: "neutral" },
  WEAK: { text: "Suy yếu", tone: "negative" },
  BEAR: { text: "Xu hướng giảm", tone: "negative" },
  CRISIS: { text: "Biến động mạnh", tone: "negative" },
};

const STATES: Record<string, { text: string; tone: Tone }> = {
  BULL: { text: "Pha tăng", tone: "positive" },
  SIDEWAY: { text: "Đi ngang", tone: "neutral" },
  BEAR: { text: "Pha giảm", tone: "negative" },
};

const REASONS: Record<string, string> = {
  SCORE_REGIME_PLAN_OK: "điểm số, thị trường chung và kế hoạch giao dịch cùng đạt điều kiện",
  SCORE_BELOW_80: "điểm chưa tới mốc 80",
  SCORE_BELOW_35: "điểm dưới 35",
  TIMING_BLOCKED_LOW_SCORE: "điểm dưới 50 và các mô hình dự báo không ủng hộ chiều tăng",
  REGIME_BEAR: "VN-Index đang trong xu hướng giảm",
  REGIME_CRISIS: "VN-Index đang biến động mạnh",
  REGIME_UNKNOWN: "chưa xác định được trạng thái VN-Index",
};

const PLAN_REASONS: Record<string, string> = {
  NON_POSITIVE_NET_EXPECTANCY: "kỳ vọng mô phỏng sau phí không dương ở mọi cặp dừng lỗ và mục tiêu đã thử",
  SIZE_BELOW_BOARD_LOT: "khối lượng theo giới hạn rủi ro nhỏ hơn một lô 100 cổ phiếu",
  ATR_UNAVAILABLE: "chưa tính được biên độ dao động ATR",
  SIMULATION_UNAVAILABLE: "chưa có kết quả mô phỏng",
  GRID_FAILED: "không tìm được cặp dừng lỗ và mục tiêu phù hợp",
};

const DATA_ISSUES: Record<string, string> = {
  STALE_DATA: "Dữ liệu chưa cập nhật phiên gần nhất",
  MISSING_SESSIONS: "Thiếu một số phiên giao dịch",
  SHORT_HISTORY: "Lịch sử giá ngắn",
  INSUFFICIENT_HISTORY: "Lịch sử giá ngắn",
  ZERO_VOLUME: "Có phiên không có khối lượng",
  ZERO_VOLUME_RATIO: "Có phiên không có khối lượng",
  OHLC_INCONSISTENT: "Có nến giá bất thường",
  NON_POSITIVE_PRICE: "Có nến giá bất thường",
  DUPLICATE_DATES: "Có nến giá trùng ngày",
  BAD_DATES: "Có nến giá sai ngày",
  FUTURE_DATA: "Có nến giá sai ngày",
};

const COMPONENTS: Record<string, string> = {
  dist: "phân phối lợi suất",
  stats: "thống kê lợi suất",
  vol: "biến động thực tế",
  ac: "tự tương quan",
  arima: "mô hình ARIMA",
  garch: "mô hình GARCH",
  hmm: "trạng thái xu hướng",
  alpha: "sức mạnh so với VN-Index",
  sr: "hỗ trợ và kháng cự",
  trend: "xu hướng 20 phiên",
  flow: "dòng tiền",
  momentum_alpha: "dự báo động lượng",
  hurst: "chỉ số Hurst",
  mean_reversion: "dự báo hồi quy về trung bình",
  simulation_risk: "mô phỏng rủi ro",
  research: "chuỗi số liệu biểu đồ",
};

const COMPONENT_REASONS: Record<string, string> = {
  INDEX_UNAVAILABLE: "thiếu dữ liệu VN-Index",
  INSUFFICIENT_HISTORY: "lịch sử giá chưa đủ dài",
  NO_COMPARISON_SESSIONS: "không đủ phiên chung với VN-Index",
  ZERO_VARIANCE: "giá không biến động",
  ZERO_VOLUME: "không có khối lượng",
};

const FACTORS: Record<string, { label: string; measures: string }> = {
  lock_safety: { label: "Rủi ro giảm giá", measures: "Khả năng lỗ quá 3% sau 10 phiên; thấp thì điểm cao" },
  trend_quality: { label: "Chất lượng xu hướng", measures: "Độ thẳng và độ dốc của giá 20 phiên" },
  liquidity: { label: "Thanh khoản", measures: "Giá trị giao dịch bình quân 20 phiên" },
  forecast_ret: { label: "Dự báo lợi suất", measures: "Dự báo 10 phiên trước phí" },
  data_quality: { label: "Chất lượng dữ liệu", measures: "Độ đầy đủ và hợp lệ của dữ liệu giá" },
  alpha_composite: { label: "Sức mạnh tương đối", measures: "Lợi suất chênh lệch với VN-Index" },
  cmf: { label: "Dòng tiền", measures: "Chaikin Money Flow 20 phiên" },
  hmm_regime: { label: "Trạng thái xu hướng", measures: "Vị trí giá so với MA20 và MA50" },
  vol_regime: { label: "Trạng thái biến động", measures: "Biến động 10 phiên so với 60 phiên" },
  sharpe: { label: "Sharpe", measures: "Lợi suất trên biến động trong quá khứ" },
  forecast_conf: { label: "Độ tin cậy dự báo", measures: "Mức ủng hộ giữa các mô hình dự báo" },
  distribution_quality: { label: "Dạng phân phối", measures: "Độ gần với phân phối chuẩn" },
};

const VOTERS: Record<string, string> = {
  momentum: "Động lượng",
  conditional_mean_reversion: "Hồi quy về trung bình",
};

const list = (items: string[]): string => (items.length < 2 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} và ${items[items.length - 1]}`);
const plus = (v: number | null): Tone | undefined => (v == null || v === 0 ? undefined : v > 0 ? "positive" : "negative");
const cell = (text: string, tone?: Tone): Cell => ({ text, tone, strong: true });

/** Table rows whose value is missing are dropped; the section says what is missing. */
type Reading = { name: string; value: string; reading: string; tone?: Tone };
function readings(items: (Reading | null | false | undefined)[]): Block[] {
  const kept = items.filter((r): r is Reading => !!r && r.value !== DASH);
  if (!kept.length) return [];
  return [{
    kind: "table",
    columns: [{ label: "Chỉ số", width: 27 }, { label: "Giá trị", align: "right", width: 17 }, { label: "Cách đọc", width: 56 }],
    rows: kept.map((r) => [r.name, cell(r.value, r.tone), r.reading]),
  }];
}

/** Drops empty column groups so that a lone chart takes the full width. */
function columns(...groups: Block[][]): Block[] {
  const kept = groups.filter((g) => g.length);
  return kept.length > 1 ? [{ kind: "columns", columns: kept }] : (kept[0] ?? []);
}

function read(report: AnalysisReport) {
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
    score: n(final.score),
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
type Data = ReturnType<typeof read>;

const reasonText = (code: string): string | null =>
  REASONS[code] ?? (code.startsWith("PLAN_") ? (PLAN_REASONS[code.slice(5)] ? "kế hoạch giao dịch chưa hợp lệ" : null) : null);

/**
 * The published 90% band is already widened by `band_scale`; the per-session cone is not.
 * Widening the cone with the same factor and formula keeps the chart and the band equal (ADR 0028).
 */
function widenedCone(d: Data): ConeRow[] {
  const k = n(d.sim.band_scale) ?? 1;
  const out = rows(d.research.cone).flatMap((r): ConeRow[] => {
    const v = [r.session, r.p05, r.p25, r.p50, r.p75, r.p95];
    if (!v.every(isNum)) return [];
    const [session, p05, p25, p50, p75, p95] = v as number[];
    const mid = (Math.log1p(p05) + Math.log1p(p95)) / 2;
    const wide = (x: number) => Math.expm1(mid + k * (Math.log1p(x) - mid));
    return [{ session, p05: wide(p05), p25: wide(p25), p50, p75: wide(p75), p95: wide(p95) }];
  });
  const last = out[out.length - 1];
  if (last && isNum(d.sim.return_p05) && isNum(d.sim.return_p95) && last.session === d.horizon) {
    last.p05 = d.sim.return_p05;
    last.p95 = d.sim.return_p95;
    if (isNum(d.sim.return_p50)) last.p50 = d.sim.return_p50;
  }
  return out;
}

const bins = (v: unknown): Bin[] =>
  rows(v).flatMap((b) => (isNum(b.lower) && isNum(b.upper) && isNum(b.probability) ? [{ lower: b.lower, upper: b.upper, probability: b.probability }] : []));

function summary(d: Data): Section {
  const trend = d.mod("trend"), alpha = d.mod("alpha"), flow = d.mod("flow"), stats = d.mod("stats"), garch = d.mod("garch");
  const vol = d.mod("vol"), hmm = d.mod("hmm"), sr = d.mod("sr");
  const loss = n(d.sim.lock_risk_prob_loss_gt_3pct), net = n(d.agreement.net_forecast_ret), rs20 = n(alpha.rs_20d);
  const cmf = n(flow.cmf_20), er = n(trend.efficiency_ratio_20), sharpe = n(stats.sharpe), dd = n(stats.max_drawdown);
  const volRatio = n(vol.vol_ratio), regime = s(d.index.regime), up = trend.direction === "UP";

  const var95 = n(obj(d.research.risk_metrics).var_95), edge = n(d.plan.expectancy_net_atr), stretch = n(d.mod("mean_reversion").z_vs_ma20_atr);

  const good: string[] = [], bad: string[] = [];
  const add = (when: boolean, text: string, side = good) => { if (when) side.push(text); };

  add(hmm.state === "BULL", "Giá đóng cửa nằm trên MA20 và MA50, tăng trên 2% trong 20 phiên.");
  add(hmm.state === "BEAR", "Giá đóng cửa nằm dưới MA20 và MA50, giảm trên 2% trong 20 phiên.", bad);
  if (er != null) add(up && er >= 0.3, `Xu hướng 20 phiên đi lên và khá thẳng, hệ số hiệu quả ${num(er)}.`);
  if (er != null) add(up && er < 0.3, `Giá tăng trong 20 phiên nhưng giằng co, hệ số hiệu quả chỉ ${num(er)}.`, bad);
  add(trend.direction === "DOWN", "Đường xu hướng 20 phiên dốc xuống.", bad);
  if (rs20 != null) add(rs20 !== 0, `${rs20 > 0 ? "Hơn" : "Kém"} VN-Index ${num(Math.abs(rs20) * 100, 1)} điểm phần trăm trong 20 phiên.`, rs20 > 0 ? good : bad);
  if (loss != null) {
    const gap = Math.round(loss * 100) - TYPICAL_LOSS_PROB * 100;
    const mean = d.validated ? `, ${gap < 0 ? "thấp hơn" : gap > 0 ? "cao hơn" : "bằng"} mức bình quân ${pct(TYPICAL_LOSS_PROB, 0)} của mẫu kiểm định` : "";
    add(true, `Mô phỏng cho ${pct(loss, 0)} khả năng lỗ quá 3% sau ${d.horizon} phiên${mean}.`, d.validated && gap < 0 ? good : bad);
  }
  if (net != null) add(true, `Dự báo ${d.horizon} phiên sau phí là ${signedPct(net)}.`, net > 0 ? good : bad);
  if (cmf != null) add(Math.abs(cmf) >= 0.05, `Dòng tiền 20 phiên nghiêng về bên ${cmf > 0 ? "mua" : "bán"}, CMF ${num(cmf)}.`, cmf > 0 ? good : bad);
  add(regime === "BULL", "VN-Index đang trong xu hướng tăng.");
  add(regime === "WEAK" || regime === "BEAR" || regime === "CRISIS", `VN-Index ở trạng thái ${REGIMES[regime]?.text.toLowerCase()}, làm giảm điểm tổng hợp.`, bad);
  if (sharpe != null) add(sharpe >= 1, `Sharpe ${num(sharpe)} trong cửa sổ dữ liệu.`);
  if (sharpe != null) add(sharpe < 0, `Sharpe âm (${num(sharpe)}): lợi suất quá khứ thấp hơn lãi suất phi rủi ro.`, bad);
  if (dd != null) add(dd <= -0.2, `Từng giảm ${pct(Math.abs(dd))} từ đỉnh trong cửa sổ dữ liệu.`, bad);
  if (volRatio != null) add(volRatio >= 1.2, `Biến động đang tăng, mức 10 phiên bằng ${num(volRatio)} lần mức 60 phiên.`, bad);
  add(d.liquidity.meets_min_adv20 === false, "Giá trị giao dịch chưa đạt ngưỡng thanh khoản tối thiểu.", bad);
  add(d.plan.valid === false, "Không có kế hoạch giao dịch đạt điều kiện.", bad);
  if (var95 != null) add(var95 < 0, `5% kịch bản xấu nhất lỗ từ ${pct(Math.abs(var95))} trở lên sau ${d.horizon} phiên.`, bad);
  if (edge != null) add(d.planValid && edge < 0.1, `Kế hoạch giao dịch chỉ hơn hoà vốn một chút sau phí, kỳ vọng ${num(edge)} ATR.`, bad);
  if (stretch != null) add(stretch > 1.5, `Giá đã đi xa trung bình 20 phiên, cao hơn ${num(stretch, 1)} lần ATR.`, bad);
  add(d.agreement.signal_strong === false && (net ?? 0) > 0, "Các mô hình dự báo chưa đồng thuận đủ mạnh ở chiều tăng.", bad);

  const watch: string[] = [];
  if (d.score != null && d.score < 80) watch.push(`Điểm cần thêm ${num(80 - d.score, 1)} để chạm mốc 80 của nhóm Rất tích cực.`);
  if (d.planValid) watch.push(`Giá xuống ${vnd(d.plan.stop_loss)} đồng là chạm mức dừng lỗ của kế hoạch.`);
  if (isNum(sr.resistance)) watch.push(`Kháng cự gần nhất ở ${vnd(sr.resistance)} đồng${isNum(sr.support) ? `, hỗ trợ gần nhất ở ${vnd(sr.support)} đồng` : ""}.`);
  else if (isNum(sr.support)) watch.push(`Hỗ trợ gần nhất ở ${vnd(sr.support)} đồng; giá đang trên mọi đỉnh gần đây.`);
  if (regime && regime !== "UNKNOWN" && regime !== "BEAR" && regime !== "CRISIS") watch.push("VN-Index chuyển sang xu hướng giảm sẽ kéo điểm xuống và chặn tín hiệu tích cực.");

  const reasons = d.reasonCodes.map(reasonText).filter((r): r is string => !!r);
  const band = isNum(d.sim.return_p05) && isNum(d.sim.return_p95);
  const lead = [
    d.action ? `Mô hình xếp ${d.symbol} vào trạng thái “${d.action.text}”${reasons.length ? ` vì ${list([...new Set(reasons)])}` : ""}.` : "",
    band ? `Dải dự báo 90% cho ${d.horizon} phiên tới đi từ ${signedPct(d.sim.return_p05)} đến ${signedPct(d.sim.return_p95)}.` : "",
  ].filter(Boolean).join(" ");
  const top = (items: string[]) => items.slice(0, 6);

  return {
    id: "summary",
    title: "Tóm tắt và kết luận",
    blocks: [
      ...(lead ? [{ kind: "lead", text: lead } as Block] : []),
      {
        kind: "kpis",
        items: [
          { label: "Điểm định lượng", value: d.score == null ? DASH : `${num(d.score, 1)}/100`, note: d.rank ? `Xếp hạng ${d.rank.text}` : undefined, tone: d.rank?.tone },
          { label: "Trạng thái mô hình", value: d.action?.text ?? DASH, tone: d.action?.tone },
          { label: "Giá đóng cửa", value: d.close == null ? DASH : `${vnd(d.close)} đ`, note: `Phiên ${day(d.session)}` },
          { label: `Dải 90% sau ${d.horizon} phiên`, value: band ? `${signedPct(d.sim.return_p05)} / ${signedPct(d.sim.return_p95)}` : DASH, note: isNum(d.sim.return_p50) ? `Trung vị ${signedPct(d.sim.return_p50)}` : undefined },
          { label: "Khả năng lỗ quá 3%", value: pct(loss, 0), note: `Sau ${d.horizon} phiên, theo mô phỏng` },
          { label: "Biến động năm", value: pct(garch.conditional_vol_annualized ?? stats.annualized_vol, 0), note: isNum(garch.conditional_vol_annualized) ? "Mức hiện tại theo GARCH" : "Tính trên cả cửa sổ" },
        ],
      },
      ...(d.score == null ? [] : [{ kind: "chart", title: "Vị trí trên thang điểm", chart: scoreScale(d.score, RANK_BANDS) } as Block]),
      {
        kind: "columns",
        columns: [
          [{ kind: "bullets", title: "Điểm hỗ trợ", tone: "positive", items: good.length ? top(good) : ["Không có chỉ số nào ủng hộ rõ rệt."] }],
          [{ kind: "bullets", title: "Rủi ro chính", tone: "negative", items: bad.length ? top(bad) : ["Các chỉ số không nêu rủi ro nổi bật; rủi ro thị trường chung vẫn còn."] }],
        ],
      },
      ...(watch.length ? [{ kind: "bullets", title: "Điều cần theo dõi", items: watch } as Block] : []),
    ],
  };
}

function scoring(d: Data): Section | null {
  const factors = obj(d.final.factors), weights = obj(d.final.weights);
  const parts = Object.keys(FACTORS)
    .flatMap((id) => (isNum(factors[id]) && isNum(weights[id]) ? [{ id, ...FACTORS[id], value: factors[id], weight: weights[id], got: factors[id] * weights[id] }] : []))
    .sort((a, b) => b.weight - a.weight);
  if (!parts.length || d.score == null) return null;
  const raw = parts.reduce((t, p) => t + p.got, 0);
  const multiplier = n(d.final.regime_multiplier) ?? 1;
  const own = parts.filter((p) => p.id !== "data_quality");
  const lost = [...own].sort((a, b) => b.weight * (100 - b.value) - a.weight * (100 - a.value)).slice(0, 2);
  const best = own.filter((p) => p.value >= 70).sort((a, b) => b.got - a.got)[0];
  const lower = (p: { id: string; label: string }) => (p.id === "sharpe" ? p.label : p.label.charAt(0).toLowerCase() + p.label.slice(1));
  return {
    id: "score",
    title: "Cấu thành điểm số",
    blocks: [
      {
        kind: "text",
        text: `${parts.length} thành phần cộng lại được ${num(raw, 1)} điểm. Nhân với hệ số thị trường ${num(multiplier)} cho điểm cuối ${num(d.score, 1)}. ${best ? `Điểm mạnh nhất là ${lower(best)}, đạt ${num(best.got, 1)} trên ${num(best.weight * 100, 0)} điểm. ` : ""}Phần điểm chưa đạt nhiều nhất nằm ở ${list(lost.map(lower))}.`,
      },
      {
        kind: "chart",
        title: "Điểm đạt được trên mức tối đa của từng thành phần",
        chart: factorBars(parts.map((p) => ({ label: p.label, got: p.got, max: p.weight * 100 }))),
        legend: [{ c: "primary", text: "Điểm đạt được" }, { c: "track", text: "Mức tối đa" }],
      },
      {
        kind: "table",
        columns: [
          { label: "Thành phần", width: 24 },
          { label: "Đo điều gì", width: 43 },
          { label: "Điểm 0–100", align: "right", width: 12 },
          { label: "Trọng số", align: "right", width: 10 },
          { label: "Đóng góp", align: "right", width: 11 },
        ],
        rows: parts.map((p) => [p.label, p.measures, num(p.value, 0), pct(p.weight, 0), cell(num(p.got, 1))]),
      },
      { kind: "note", text: "Điểm mô tả trạng thái hiện tại theo thang tuyệt đối, không phải xác suất tăng giá." },
    ],
  };
}

function trendSection(d: Data): Section {
  const trend = d.mod("trend"), alpha = d.mod("alpha"), flow = d.mod("flow"), sr = d.mod("sr"), hmm = d.mod("hmm");
  const er = n(trend.efficiency_ratio_20), cmf = n(flow.cmf_20), beta = n(alpha.beta), rs10 = n(alpha.rs_10d), rs20 = n(alpha.rs_20d);
  const state = STATES[s(hmm.state)], regime = REGIMES[s(d.index.regime)];
  const direction = trend.direction === "UP" ? "đi lên" : trend.direction === "DOWN" ? "đi xuống" : "đi ngang";
  const timeline = rows(d.research.regime).flatMap((r) => (s(r.date) && STATES[s(r.state)] ? [{ date: s(r.date), state: s(r.state) }] : []));
  const share = (id: string) => timeline.filter((x) => x.state === id).length / timeline.length;
  const gap = (p: number) => (d.close ? `Cách giá đóng cửa ${signedPct(p / d.close - 1)}; ` : "");
  const versus = (v: number | null) => (v == null ? "" : v > 0 ? "Cổ phiếu tăng nhiều hơn hoặc giảm ít hơn chỉ số" : v < 0 ? "Cổ phiếu tăng ít hơn hoặc giảm nhiều hơn chỉ số" : "Ngang với chỉ số");

  const text = [
    isNum(trend.efficiency_ratio_20) ? `Đường xu hướng 20 phiên của ${d.symbol} ${direction}${state ? `; vị trí so với MA20 và MA50 cho trạng thái ${state.text.toLowerCase()}` : ""}.` : "",
    rs20 != null ? `So với VN-Index, cổ phiếu ${rs20 >= 0 ? "hơn" : "kém"} ${num(Math.abs(rs20) * 100, 1)} điểm phần trăm sau 20 phiên${rs10 != null ? ` và ${rs10 >= 0 ? "hơn" : "kém"} ${num(Math.abs(rs10) * 100, 1)} điểm sau 10 phiên` : ""}.` : "Không có dữ liệu VN-Index để so sánh sức mạnh tương đối trong lần phân tích này.",
  ].filter(Boolean).join(" ");

  return {
    id: "trend",
    title: "Xu hướng, dòng tiền và thị trường chung",
    blocks: [
      { kind: "text", text },
      ...(timeline.length > 1
        ? [{
            kind: "chart",
            title: `Trạng thái xu hướng theo phiên, ${timeline.length} phiên gần nhất`,
            chart: regimeStrip(timeline),
            legend: [
              { c: "positive", text: `Pha tăng ${pct(share("BULL"), 0)}` },
              { c: "neutral", text: `Đi ngang ${pct(share("SIDEWAY"), 0)}` },
              { c: "negative", text: `Pha giảm ${pct(share("BEAR"), 0)}` },
            ],
          } as Block]
        : []),
      ...readings([
        { name: "Hệ số hiệu quả 20 phiên", value: num(er), reading: er == null ? "" : er >= 0.6 ? "Giá đi gần như một đường thẳng" : er >= 0.3 ? "Giá có hướng, còn nhiễu" : "Giá giằng co, xu hướng chưa rõ" },
        { name: "R² đường xu hướng", value: num(trend.r_squared), reading: "Phần biến động 20 phiên mà đường xu hướng giải thích được, từ 0 đến 1" },
        { name: "Dòng tiền CMF 20", value: num(cmf), tone: cmf != null && Math.abs(cmf) >= 0.05 ? plus(cmf) : undefined, reading: cmf == null ? "" : Math.abs(cmf) < 0.05 ? "Mua và bán gần cân bằng" : cmf > 0 ? "Khối lượng tập trung ở phiên đóng cửa gần mức cao" : "Khối lượng tập trung ở phiên đóng cửa gần mức thấp" },
        { name: "Chênh lệch VN-Index 10 phiên", value: signedPct(rs10), tone: plus(rs10), reading: versus(rs10) },
        { name: "Chênh lệch VN-Index 20 phiên", value: signedPct(rs20), tone: plus(rs20), reading: versus(rs20) },
        { name: "Beta", value: num(beta), reading: beta == null ? "" : Math.abs(beta) < 0.2 ? "Hầu như không đi theo VN-Index" : `VN-Index đổi 1% thì cổ phiếu đổi khoảng ${num(Math.abs(beta))}% ${beta > 0 ? "cùng" : "ngược"} chiều` },
        isNum(sr.support) && { name: "Hỗ trợ gần nhất", value: vnd(sr.support), reading: capitalize(`${gap(sr.support)}đáy gần nhất dưới giá trong 120 phiên`) },
        isNum(sr.resistance) && { name: "Kháng cự gần nhất", value: vnd(sr.resistance), reading: capitalize(`${gap(sr.resistance)}đỉnh gần nhất trên giá trong 120 phiên`) },
      ]),
      ...(regime
        ? [
            { kind: "heading", text: "VN-Index" } as Block,
            {
              kind: "kpis",
              items: [
                { label: "Trạng thái", value: regime.text, tone: regime.tone, note: isNum(d.final.regime_multiplier) ? `Hệ số nhân điểm ${num(d.final.regime_multiplier)}` : undefined },
                { label: "1 phiên", value: signedPct(d.index.ret_1d), tone: plus(n(d.index.ret_1d)) },
                { label: "5 phiên", value: signedPct(d.index.ret_5d), tone: plus(n(d.index.ret_5d)) },
                { label: "20 phiên", value: signedPct(d.index.ret_20d), tone: plus(n(d.index.ret_20d)) },
              ],
            } as Block,
          ]
        : []),
    ],
  };
}

function riskSection(d: Data): Section {
  const stats = d.mod("stats"), vol = d.mod("vol"), dist = d.mod("dist"), garch = d.mod("garch");
  const metrics = obj(d.research.risk_metrics);
  const dd = rows(d.research.drawdown).flatMap((p) => (s(p.date) && isNum(p.value) ? [{ date: s(p.date), value: p.value }] : []));
  const daily = bins(d.research.return_distribution);
  const kurt = n(dist.excess_kurtosis), skew = n(dist.skew), ratio = n(vol.vol_ratio), sharpe = n(stats.sharpe);
  const vols = [
    { label: "10 phiên", value: n(vol.vol_10) },
    { label: "20 phiên", value: n(vol.vol_20) },
    { label: "60 phiên", value: n(vol.vol_60) },
    { label: "GARCH hiện tại", value: n(garch.conditional_vol_annualized), strong: true },
  ].filter((v): v is { label: string; value: number; strong?: boolean } => v.value != null);
  const now = dd[dd.length - 1];
  const text = [
    isNum(stats.max_drawdown) ? `Trong cửa sổ dữ liệu, ${d.symbol} từng giảm sâu nhất ${pct(Math.abs(stats.max_drawdown))} từ đỉnh${now ? `; hiện ${now.value > -0.0005 ? "đang ở đỉnh" : `thấp hơn đỉnh ${pct(Math.abs(now.value))}`}` : ""}.` : "",
    ratio != null ? `Biến động 10 phiên bằng ${num(ratio)} lần mức 60 phiên, tức là ${ratio >= 1.2 ? "đang tăng" : ratio <= 0.8 ? "đang lắng xuống" : "gần mức thường gặp"}.` : "",
  ].filter(Boolean).join(" ");
  return {
    id: "risk",
    title: "Rủi ro và biến động",
    blocks: [
      ...(text ? [{ kind: "text", text } as Block] : []),
      ...(dd.length > 1 && dd.some((p) => p.value < 0) ? [{ kind: "chart", title: "Mức giảm so với đỉnh trước đó", chart: drawdownArea(dd) } as Block] : []),
      ...columns(
        daily.length > 1 ? [{ kind: "chart", title: "Phân bố lợi suất ngày (% số phiên)", chart: histogram(daily, "Phân bố lợi suất ngày") }] : [],
        vols.length > 1 ? [{ kind: "chart", title: "Biến động quy năm", chart: pctBars(vols, vols.map((v) => `${v.label} ${pct(v.value)}`).join("; ")) }] : [],
      ),
      ...readings([
        { name: "Sharpe", value: num(sharpe), tone: plus(sharpe), reading: "Lợi suất vượt lãi suất 4,5%/năm trên mỗi đơn vị biến động" },
        { name: "Sortino", value: num(stats.sortino), tone: plus(n(stats.sortino)), reading: "Như Sharpe, chỉ tính biến động ở chiều giảm" },
        { name: "Phiên giảm mạnh nhất", value: signedPct(stats.min_daily), reading: isNum(stats.max_daily) ? `Phiên tăng mạnh nhất ${signedPct(stats.max_daily)}` : "Trong cửa sổ dữ liệu" },
        { name: "Tỷ lệ phiên tăng", value: pct(stats.positive_ratio, 0), reading: "Số phiên tăng trên tổng số phiên đã qua, không phải dự báo" },
        { name: "Độ nhọn vượt chuẩn", value: num(kurt), reading: kurt == null ? "" : kurt > 1 ? "Phiên biến động cực mạnh xảy ra nhiều hơn phân phối chuẩn" : "Đuôi phân phối gần với phân phối chuẩn" },
        { name: "Độ lệch", value: num(skew), reading: skew == null ? "" : skew < -0.3 ? "Phiên giảm sâu nổi bật hơn phiên tăng mạnh" : skew > 0.3 ? "Phiên tăng mạnh nổi bật hơn phiên giảm sâu" : "Hai chiều tăng và giảm khá cân đối" },
        { name: `VaR 95%, ${d.horizon} phiên`, value: signedPct(metrics.var_95), reading: "5% kịch bản xấu nhất lỗ từ mức này trở lên, trước khi giãn dải" },
        { name: `CVaR 95%, ${d.horizon} phiên`, value: signedPct(metrics.cvar_95), reading: "Mức lỗ bình quân của nhóm 5% kịch bản xấu nhất" },
      ]),
    ],
  };
}

function forecastSection(d: Data): Section {
  const path = widenedCone(d), last = path[path.length - 1];
  const terminal = bins(d.research.terminal_distribution);
  const var95 = n(obj(d.research.risk_metrics).var_95);
  const scale = n(d.sim.band_scale);
  const a = d.agreement;
  const forecast = n(a.forecast_ret), net = n(a.net_forecast_ret), cost = n(d.cost.roundtrip_bps);
  const price = (r: number) => (d.close == null ? DASH : vnd(d.close * (1 + r)));
  const cases = last
    ? ([["Xấu (phân vị 5%)", last.p05], ["Thận trọng (25%)", last.p25], ["Trung vị (50%)", last.p50], ["Thuận lợi (75%)", last.p75], ["Tốt (phân vị 95%)", last.p95]] as const)
    : isNum(d.sim.return_p05) && isNum(d.sim.return_p50) && isNum(d.sim.return_p95)
      ? ([["Xấu (phân vị 5%)", d.sim.return_p05], ["Trung vị (50%)", d.sim.return_p50], ["Tốt (phân vị 95%)", d.sim.return_p95]] as const)
      : [];
  const voters = rows(a.voters).filter((v) => VOTERS[s(v.model)] && v.available !== false);
  if (!cases.length && forecast == null) return { id: "forecast", title: `Dự báo ${d.horizon} phiên`, blocks: [{ kind: "text", text: "Lần phân tích này không có kết quả mô phỏng và dự báo." }] };
  const sims = n(d.sim.sims);
  return {
    id: "forecast",
    title: `Dự báo và kịch bản ${d.horizon} phiên`,
    blocks: [
      ...(cases.length
        ? [{
            kind: "text",
            text: `${sims ? `${num(sims, 0)} đường giá` : "Các đường giá"} được mô phỏng từ chính biến động đã qua của ${d.symbol}, mỗi phiên bị chặn theo biên độ ${pct(d.sim.price_limit_pct, 0)}. ${scale && scale !== 1 ? `Dải dự báo đã giãn ${num(scale)} lần theo kiểm định lịch sử để không quá hẹp so với thực tế.` : ""}`.trim(),
          } as Block]
        : [{ kind: "text", text: "Lần phân tích này không có kết quả mô phỏng, nên không có dải dự báo và kịch bản giá." } as Block]),
      ...(path.length
        ? [{
            kind: "chart",
            title: "Lợi suất tích luỹ theo phiên",
            chart: cone(path),
            legend: [{ c: "accent", text: "Trung vị" }, { c: "primary", text: "Vùng đậm: 50% kịch bản; vùng nhạt: 90%" }],
          } as Block]
        : []),
      ...columns(
        cases.length
          ? [{
              kind: "table",
              columns: [{ label: `Kịch bản sau ${d.horizon} phiên`, width: 48 }, { label: "Lợi suất", align: "right", width: 24 }, { label: "Giá (đồng)", align: "right", width: 28 }],
              rows: cases.map(([name, r]) => [name, cell(signedPct(r), plus(r)), price(r)]),
            }]
          : [],
        terminal.length > 1
          ? [{ kind: "chart", title: `Lợi suất cuối kỳ, trước khi giãn dải (% kịch bản)`, chart: histogram(terminal, `Phân bố lợi suất sau ${d.horizon} phiên`, var95 != null && var95 < 0 ? { value: var95, name: "VaR 95%" } : undefined) }]
          : [],
      ),
      ...(forecast != null
        ? [
            { kind: "heading", text: "Dự báo hướng" } as Block,
            {
              kind: "text",
              text: `Các mô hình hướng cho dự báo ${signedPct(forecast)}${cost != null ? `; trừ ${pct(cost / 10_000, 2)} phí và thuế khứ hồi còn ${signedPct(net)}` : ""}. ${a.signal_strong === true ? "Các mô hình đồng thuận đủ mạnh ở chiều tăng." : "Mức đồng thuận chưa đủ để coi là tín hiệu mạnh."}${d.validated ? " Kiểm định 2023–2026 cho thấy thành phần dự báo này gần như không có khả năng xếp hạng cổ phiếu, nên nó chỉ chiếm 10% điểm số." : ""}`,
            } as Block,
            ...(voters.length
              ? [{
                  kind: "table",
                  columns: [{ label: "Mô hình", width: 40 }, { label: "Hướng", width: 20 }, { label: "Dự báo", align: "right", width: 20 }, { label: "Trọng số", align: "right", width: 20 }],
                  rows: voters.map((v) => [VOTERS[s(v.model)], isNum(v.direction) ? (v.direction > 0 ? "Tăng" : v.direction < 0 ? "Giảm" : "Không rõ") : DASH, cell(signedPct(v.forecast_ret), plus(n(v.forecast_ret))), num(v.weight)]),
                } as Block]
              : []),
          ]
        : []),
    ],
  };
}

function planSection(d: Data): Section {
  const p = d.plan, sr = d.mod("sr"), c = d.cost;
  const rate = (bps: unknown) => (isNum(bps) ? pct(bps / 10_000, 2) : DASH);
  const costs: Block[] = isNum(c.roundtrip_bps)
    ? [
        { kind: "heading", text: "Chi phí giao dịch" },
        {
          kind: "kpis",
          items: [
            { label: "Tổng mua và bán", value: rate(c.roundtrip_bps) },
            { label: "Phí môi giới, mỗi chiều", value: rate(c.commission_bps_per_side) },
            { label: "Thuế bán", value: rate(c.sell_tax_bps) },
            { label: "Trượt giá ước tính, mỗi chiều", value: rate(c.slippage_bps_per_side) },
          ],
        },
      ]
    : [];
  if (!d.planValid) {
    const why = PLAN_REASONS[s(p.reason)];
    return {
      id: "plan",
      title: "Kế hoạch giao dịch",
      blocks: [
        { kind: "text", text: `Không có kế hoạch giao dịch đạt điều kiện ở phiên này${why ? `: ${why}` : ""}. Báo cáo vì vậy không nêu giá vào, dừng lỗ, mục tiêu hay khối lượng.` },
        ...costs,
      ],
    };
  }
  const tp1 = n(p.tp1), tp2 = n(p.tp2) ?? n(p.take_profit), stop = n(p.stop_loss);
  const levels: Level[] = [];
  if (stop != null) levels.push({ label: "Dừng lỗ", price: stop, role: "negative" });
  if (d.close != null) levels.push({ label: "Giá vào", price: d.close, role: "ink" });
  if (tp1 != null) levels.push({ label: "Mục tiêu 1", price: tp1, role: "positive" });
  if (tp2 != null) levels.push({ label: tp1 != null ? "Mục tiêu 2" : "Mục tiêu", price: tp2, role: "positive" });
  if (isNum(sr.support)) levels.push({ label: "Hỗ trợ", price: sr.support, role: "neutral" });
  if (isNum(sr.resistance)) levels.push({ label: "Kháng cự", price: sr.resistance, role: "neutral" });
  const account = n(p.account_size_vnd), risk = n(p.risk_vnd), value = n(p.position_value_vnd);
  const kelly = n(p.kelly_fraction), waiting = d.action && d.action !== ACTIONS.BUY_NOW;
  return {
    id: "plan",
    title: "Kế hoạch giao dịch",
    blocks: [
      {
        kind: "text",
        text: `${waiting ? `Kế hoạch đạt điều kiện về quy mô và kỳ vọng sau phí, nhưng mô hình đang ở trạng thái “${d.action.text}”. Các mức dưới đây để tham khảo, chưa phải tín hiệu vào lệnh.` : "Kế hoạch đạt điều kiện về quy mô và kỳ vọng sau phí."} Giá vào là giá đóng cửa phiên ${day(d.session)}.`,
      },
      ...(levels.length > 1
        ? [{ kind: "chart", title: "Các mức giá (đồng)", chart: priceLadder(levels), legend: [{ c: "negative", text: "Vùng lỗ" }, { c: "positive", text: "Vùng lãi" }, { c: "neutral", text: "Hỗ trợ, kháng cự" }] } as Block]
        : []),
      ...readings([
        { name: "Dừng lỗ", value: vnd(stop), tone: "negative", reading: `${signedPct(p.stop_pct)} so với giá vào, bằng ${num(p.stop_atr_multiple, 1)} lần ATR 14 phiên (${vnd(p.atr14)} đồng)` },
        tp1 != null && d.close != null && { name: "Mục tiêu 1", value: vnd(tp1), tone: "positive", reading: `${signedPct(tp1 / d.close - 1)} so với giá vào, mốc chốt một phần` },
        { name: tp1 != null ? "Mục tiêu 2" : "Mục tiêu", value: vnd(tp2), tone: "positive", reading: `${signedPct(p.target_pct)} so với giá vào, bằng ${num(p.target_atr_multiple, 1)} lần ATR` },
        { name: "Lãi trên lỗ", value: `${num(p.reward_risk)} lần`, reading: "Khoảng cách tới mục tiêu xa nhất chia cho khoảng cách tới dừng lỗ, trước phí" },
        { name: "Kỳ vọng sau phí", value: `${num(p.expectancy_net_atr)} ATR`, tone: plus(n(p.expectancy_net_atr)), reading: isNum(p.expectancy_net_atr) && p.expectancy_net_atr < 0.1 ? "Lãi lỗ bình quân trong mô phỏng, chỉ cao hơn hoà vốn một chút" : "Lãi lỗ bình quân trong mô phỏng" },
        { name: "Khối lượng", value: `${num(p.quantity_shares, 0)} cp`, reading: `${vndShort(value)} đồng${account && value != null ? `, bằng ${pct(value / account)} vốn tham chiếu ${vndShort(account)}` : ""}` },
        { name: "Lỗ tối đa nếu dừng lỗ", value: `${vndShort(risk)}`, reading: `${account && risk != null ? `${pct(risk / account, 2)} vốn tham chiếu` : "Theo vốn tham chiếu"}, chưa tính phí và trượt giá` },
        kelly != null && { name: "Tỷ lệ Kelly", value: pct(kelly, 0), reading: "Tính từ mô phỏng, đã chặn ở 25%; không phải tỷ trọng khuyến nghị" },
      ]),
      { kind: "note", text: `Cổ phiếu về tài khoản sau T+2, nên lệnh dừng lỗ không thực hiện được trong ${num(p.min_hold_sessions, 0)} phiên đầu. Biên độ và bước giá tính theo quy tắc ${s(p.tick_assumption) || "HOSE"}.` },
      ...costs,
    ],
  };
}

function statsSection(d: Data, sessions: number | null): Section | null {
  const ac = obj(d.mod("ac").autocorr), arima = d.mod("arima"), garch = d.mod("garch"), dist = d.mod("dist"), hurst = d.mod("hurst"), mr = d.mod("mean_reversion");
  const lags = Object.keys(ac)
    .flatMap((k) => (isNum(ac[k]) ? [{ lag: Number(k.split("_")[1]), value: ac[k] as number }] : []))
    .sort((a, b) => a.lag - b.lag);
  const band = sessions ? 1.96 / Math.sqrt(sessions) : null;
  const beyond = band == null ? [] : lags.filter((l) => Math.abs(l.value) > band);
  const adf = n(arima.adf_p), jb = n(dist.jarque_bera_p), pers = n(garch.persistence), h = n(hurst.hurst), z = n(mr.z_vs_ma20_atr);
  const order = Array.isArray(arima.order) ? arima.order.join(", ") : null;
  const p = (v: number | null) => (v == null ? DASH : v < 0.001 ? "p < 0,001" : `p = ${num(v, 3)}`);
  const table = readings([
    { name: "Tính dừng (ADF)", value: p(adf), reading: adf == null ? "" : adf < 0.05 ? "Chuỗi lợi suất dừng, dùng được cho mô hình chuỗi thời gian" : "Chưa đủ bằng chứng chuỗi lợi suất dừng, kết quả ARIMA kém tin cậy" },
    { name: "Phân phối chuẩn (Jarque–Bera)", value: p(jb), reading: jb == null ? "" : jb < 0.05 ? "Lợi suất không theo phân phối chuẩn; mô phỏng dùng mẫu lịch sử nên không phụ thuộc giả định này" : "Chưa bác bỏ được phân phối chuẩn" },
    order != null && { name: `ARIMA(${order})`, value: signedPct(arima.next_return_forecast, 2), reading: "Dự báo lợi suất phiên kế tiếp, không tham gia điểm số" },
    { name: "GARCH: độ dai dẳng", value: num(pers), reading: pers == null ? "" : `${pers >= 0.9 ? "Cú sốc biến động tắt chậm" : "Cú sốc biến động tắt khá nhanh"}${isNum(garch.half_life) ? `, giảm một nửa sau khoảng ${num(garch.half_life, 1)} phiên` : ""}` },
    { name: "Chỉ số Hurst", value: num(h), reading: h == null ? "" : hurst.regime === "PERSISTENT" ? "Trên 0,55: giá có xu hướng tiếp diễn" : hurst.regime === "MEAN_REVERTING" ? "Dưới 0,45: giá có xu hướng quay về trung bình" : "Quanh 0,5: gần với bước ngẫu nhiên" },
    { name: "Khoảng cách tới MA20", value: z == null ? DASH : `${num(z)} ATR`, reading: z == null ? "" : Math.abs(z) > 1.5 ? "Giá đã lệch xa trung bình 20 phiên" : "Giá còn gần trung bình 20 phiên" },
  ]);
  if (!lags.length && !table.length) return null;
  return {
    id: "statistics",
    title: "Kiểm định thống kê",
    blocks: [
      ...(lags.length
        ? [
            {
              kind: "text",
              text: `Tự tương quan cho biết lợi suất các phiên trước có giúp đoán phiên sau hay không. ${band == null ? "" : beyond.length ? `Có ${beyond.length} trên ${lags.length} độ trễ vượt vùng nhiễu 95% (trễ ${list(beyond.map((l) => String(l.lag)))}). Với ${lags.length} phép thử, một độ trễ vượt ngưỡng vẫn có thể do ngẫu nhiên.` : `Không độ trễ nào vượt vùng nhiễu 95%, nên chuỗi giá đã qua gần như không giúp đoán phiên kế tiếp.`}`.trim(),
            } as Block,
            {
              kind: "chart",
              title: "Tự tương quan lợi suất theo độ trễ (phiên)",
              chart: autocorrelation(lags, band),
              legend: [{ c: "primary", text: "Trong vùng nhiễu" }, ...(beyond.length ? [{ c: "accent" as const, text: "Vượt vùng nhiễu" }] : []), ...(band == null ? [] : [{ c: "muted" as const, text: `Đường đứt: ±${num(band)}` }])],
            } as Block,
          ]
        : []),
      ...table,
    ],
  };
}

function signalsSection(report: AnalysisReport): Section | null {
  const groups = obj(obj(report.scoring).groups);
  const parts = ([["strong", "Sức mạnh"], ["accumulation", "Tích luỹ"], ["distribution", "Phân phối"]] as const).flatMap(([id, title]) => {
    const items = Object.entries(obj(obj(groups[id]).criteria)).filter(([code]) => CRITERIA[code]);
    return items.length ? [{ id, title, items, hit: items.filter(([, v]) => obj(v).state === "TRUE").length }] : [];
  });
  if (!parts.length) return null;
  const get = (id: string) => parts.find((g) => g.id === id);
  const line = parts.map((g) => `${g.hit}/${g.items.length} dấu hiệu ${g.title.toLowerCase()}`);
  return {
    id: "signals",
    title: "Dấu hiệu kỹ thuật",
    blocks: [
      { kind: "text", text: `Phiên này có ${list(line)}.${get("distribution") ? " Dấu hiệu phân phối cho thấy bên bán đang chiếm ưu thế, nên càng ít càng tốt." : ""} Các dấu hiệu này mô tả giá và khối lượng, không cộng vào điểm định lượng.` },
      {
        kind: "columns",
        columns: parts.map((g): Block[] => [{
          kind: "table",
          columns: [{ label: g.title, width: 72 }, { label: `${g.hit}/${g.items.length}`, align: "right", width: 28 }],
          rows: g.items.map(([code, v]) => {
            const state = obj(v).state;
            return [
              DICTIONARY[CRITERIA[code]].vi,
              state === "TRUE" ? cell("Có", g.id === "distribution" ? "negative" : "positive") : state === "FALSE" ? "Không" : "Thiếu",
            ];
          }),
        }]),
      },
    ],
  };
}

function methodSection(d: Data, report: AnalysisReport, sessions: number | null): Section {
  const q = d.quality;
  const issues = [...new Set(rows(q.deductions).map((x) => DATA_ISSUES[s(x.code)] ?? "Có điểm bị trừ khi kiểm tra chất lượng dữ liệu"))];
  const missing = Object.entries(obj(d.deep.component_errors)).map(([id, why]) => `${COMPONENTS[id] ?? "một thành phần"}${COMPONENT_REASONS[s(why)] ? ` (${COMPONENT_REASONS[s(why)]})` : ""}`);
  const start = d.research.start, end = d.research.end ?? report.last_session;
  const facts: Cell[][] = [
    ["Dữ liệu", `${num(sessions, 0)} nến ngày${s(start) ? `, từ ${day(start)} đến ${day(end)}` : `, đến ${day(end)}`}`],
    ["Chất lượng dữ liệu", `${num(q.score, 0)}/100${issues.length ? `. ${issues.join(". ")}` : ". Không có điểm trừ"}`],
    ["Thanh khoản 20 phiên", `${vndShort(d.liquidity.adv20_vnd)} đồng mỗi phiên${s(d.liquidity.tier) ? `, nhóm ${s(d.liquidity.tier)} trên thang A–D` : ""}`],
    ["Thành phần thiếu", missing.length ? capitalize(missing.join("; ")) : "Không có"],
    ["Phiên bản mô hình", s(d.deep.policy) || DASH],
  ];
  return {
    id: "method",
    title: "Dữ liệu, phương pháp và giới hạn",
    blocks: [
      { kind: "table", columns: [{ label: "Mục", width: 27 }, { label: "Nội dung", width: 73 }], rows: facts },
      ...(d.validated
        ? [
            { kind: "heading", text: "Kiểm định lịch sử của mô hình" } as Block,
            { kind: "text", text: "Mô hình được chạy lùi trên 711 mã HOSE và HNX, 190 mốc từ 03/2019 đến 11/2026, tổng 28.894 lần chấm điểm." } as Block,
            {
              kind: "table",
              columns: [{ label: "Phép đo", width: 45 }, { label: "Kết quả", align: "right", width: 12 }, { label: "Ý nghĩa", width: 43 }],
              rows: [
                ["Rank IC giữa điểm và lợi suất 10 phiên sau", cell("0,047"), "Có liên hệ nhưng yếu (t = 3,0); giai đoạn 2023–2026 còn 0,029 (t = 1,8)"],
                ["Dải 90% chứa kết quả thật", cell("92,6%"), "Độ rộng của dải khớp với thực tế"],
                ["Lợi suất vượt của nhóm Tín hiệu tích cực", cell("+0,99%"), "So với bình quân các mã, 10 phiên, trước phí; từng giai đoạn chưa đủ ý nghĩa thống kê"],
                ["Lợi suất vượt của nhóm Rủi ro cao", cell("−0,39%"), "Cùng cách đo như trên"],
              ],
            } as Block,
          ]
        : []),
      {
        kind: "bullets",
        title: "Giới hạn cần biết",
        items: [
          "Báo cáo chỉ dùng giá và khối lượng. Không có định giá, kết quả kinh doanh, tin tức hay sự kiện doanh nghiệp.",
          ...(d.validated
            ? [
                "Trọng số điểm được chọn khi đã biết kết quả 2023–2026, nên giai đoạn này không phải kiểm định độc lập.",
                "Mẫu kiểm định chỉ gồm mã còn niêm yết, vì vậy kết quả có thể đẹp hơn thực tế.",
              ]
            : []),
          "Mô hình chưa hiệu chỉnh được xác suất tăng giá, nên báo cáo không nêu con số này.",
          `Biên độ và bước giá tính theo quy tắc ${s(d.deep.exchange_assumption) || "HOSE"} cho mọi mã.`,
        ],
      },
    ],
  };
}

export function buildFullReport(report: AnalysisReport, createdAt?: string | null): FullReport | null {
  if (!report.deep) return null;
  const d = read(report);
  const sessions = n(d.research.observations) ?? n(report.bars_count) ?? n(d.quality.sessions);
  const sections = [
    summary(d),
    scoring(d),
    trendSection(d),
    riskSection(d),
    forecastSection(d),
    planSection(d),
    statsSection(d, sessions),
    signalsSection(report),
    methodSection(d, report, sessions),
  ].filter((x): x is Section => x !== null);
  return {
    symbol: d.symbol,
    session: day(d.session),
    createdAt: dateTime(report.generated_at || createdAt),
    headline: d.score == null ? "Báo cáo định lượng" : `Điểm ${num(d.score, 1)}/100${d.rank ? `, xếp hạng ${d.rank.text}` : ""}`,
    fileName: `QuanTik-${d.symbol}-${d.session || "bao-cao"}.pdf`,
    sections,
    disclaimer: DICTIONARY.canh_bao_mo_hinh.vi,
  };
}
