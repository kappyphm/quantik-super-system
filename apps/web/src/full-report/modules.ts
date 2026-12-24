import { widenedCone } from "@/design-quant/lib/widened-cone";
import { autocorrelation, cone, drawdownArea, factorBars, histogram, pathLine, pctBars, priceLadder, regimeStrip, type Level } from "./charts";
import { DASH, capitalize, day, isNum, num, pct, signedPct, vnd, vndShort } from "./format";
import { ACTIONS, COMPONENTS, COMPONENT_REASONS, DATA_ISSUES, FACTORS, PLAN_REASONS, REGIMES, STATES, VOTERS } from "./labels";
import { bins, cell, columns, list, n, obj, plus, readings, rows, s, type Data } from "./read";
import { insight, normalCdf } from "./insight";
import type { Block, Cell, Section, Tone } from "./types";

/*
 * The sixteen modules of the Quant report, in the order of the original design. Each one
 * shows every figure its model published; a model without a result says so.
 */

/** A module also gives one line to the overview table. */
export type Module = Section & { no: string; result: string; reading: string; tone?: Tone };
const ABSENT = "Thiếu dữ liệu";
type Draft = Omit<Module, "no">;

const p3 = (v: number | null) => (v == null ? DASH : v < 0.001 ? "p < 0,001" : `p = ${num(v, 3)}`);
const what = (text: string): Block => ({ kind: "note", text });
const text = (value: string): Block[] => (value ? [{ kind: "text", text: value }] : []);

/** Why a component gave no result, in the reader's words; empty when the engine did not say. */
function whyMissing(d: Data, ...components: string[]): string {
  const errors = obj(d.deep.component_errors);
  return components.map((c) => COMPONENT_REASONS[s(errors[c])]).find(Boolean) ?? "";
}

/** The model gave no result: the section keeps its place, says why and shows no figure. */
function absent(d: Data, id: string, title: string, about: string, ...components: string[]): Draft {
  const why = whyMissing(d, ...components);
  return {
    id,
    title,
    result: ABSENT,
    reading: why ? capitalize(why) : "Lần phân tích này không có kết quả",
    blocks: [what(about), { kind: "text", text: `Lần phân tích này không có kết quả cho phần này${why ? `: ${why}` : ""}. Thiếu kết quả không có nghĩa là trung tính.` }],
  };
}

function statistics(d: Data): Draft {
  const id = "statistics", title = "Hiệu suất", about = "Đo lợi suất, hiệu quả so với biến động và mức sụt giảm đã xảy ra trong cửa sổ dữ liệu.";
  const m = d.mod("stats"), sharpe = n(m.sharpe), low = n(m.max_drawdown);
  if (sharpe == null && low == null && n(m.std_daily) == null) return absent(d, id, title, about, "stats");
  const dd = rows(d.research.drawdown).flatMap((p) => (s(p.date) && isNum(p.value) ? [{ date: s(p.date), value: p.value }] : []));
  const now = dd[dd.length - 1];
  return {
    id,
    title,
    result: `Sharpe ${num(sharpe)}`,
    tone: plus(sharpe),
    reading: low == null ? "Lợi suất so với biến động" : `Từng giảm sâu nhất ${pct(Math.abs(low))} từ đỉnh`,
    blocks: [
      what(about),
      ...text(low == null ? "" : `Trong cửa sổ dữ liệu, ${d.symbol} từng giảm sâu nhất ${pct(Math.abs(low))} từ đỉnh${now ? `; hiện ${now.value > -0.0005 ? "đang ở đỉnh" : `thấp hơn đỉnh ${pct(Math.abs(now.value))}`}` : ""}.`),
      ...(dd.length > 1 && dd.some((p) => p.value < 0) ? [{ kind: "chart", title: "Mức giảm so với đỉnh trước đó", chart: drawdownArea(dd) } as Block] : []),
      ...readings([
        { name: "Sharpe", value: num(sharpe), tone: plus(sharpe), reading: "Lợi suất vượt lãi suất 4,5%/năm trên mỗi đơn vị biến động" },
        { name: "Sortino", value: num(m.sortino), tone: plus(n(m.sortino)), reading: "Như Sharpe, chỉ tính biến động ở chiều giảm" },
        { name: "Lợi suất bình quân ngày", value: signedPct(m.mean_daily, 3), tone: plus(n(m.mean_daily)), reading: "Trung bình các phiên đã qua, không phải dự báo" },
        { name: "Độ lệch chuẩn ngày", value: pct(m.std_daily, 2), reading: "Mức dao động thường gặp của một phiên" },
        { name: "Biến động quy năm", value: pct(m.annualized_vol), reading: "Độ lệch chuẩn ngày quy về một năm" },
        { name: "Sụt giảm sâu nhất", value: signedPct(low), tone: plus(low), reading: "Từ một đỉnh tới đáy sau đó, đã xảy ra trong cửa sổ" },
        { name: "Phiên giảm mạnh nhất", value: signedPct(m.min_daily), reading: isNum(m.max_daily) ? `Phiên tăng mạnh nhất ${signedPct(m.max_daily)}` : "Trong cửa sổ dữ liệu" },
        { name: "Tỷ lệ phiên tăng", value: pct(m.positive_ratio, 0), reading: "Số phiên tăng trên tổng số phiên đã qua, không phải dự báo" },
      ]),
    ],
  };
}

function distribution(d: Data): Draft {
  const id = "distribution", title = "Phân phối", about = "Kiểm tra lợi suất ngày có theo phân phối chuẩn không, tức phiên cực mạnh hiếm hay thường gặp.";
  const m = d.mod("dist"), kurt = n(m.excess_kurtosis), skew = n(m.skew), jb = n(m.jarque_bera_p), rejects = n(m.reject_count);
  if (kurt == null && skew == null) return absent(d, id, title, about, "dist");
  const daily = bins(d.research.return_distribution), mean = n(d.mod("stats").mean_daily), sd = n(d.mod("stats").std_daily);
  const normal = mean != null && sd ? daily.map((b) => normalCdf((b.upper - mean) / sd) - normalCdf((b.lower - mean) / sd)) : undefined;
  const verdict = rejects == null ? "" : rejects === 0 ? "Không phép kiểm tra nào bác bỏ phân phối chuẩn" : `${rejects}/3 phép kiểm tra bác bỏ phân phối chuẩn`;
  return {
    id,
    title,
    result: rejects == null ? num(kurt) : rejects === 0 ? "Gần chuẩn" : "Khác chuẩn",
    tone: rejects == null ? undefined : rejects === 0 ? "positive" : rejects === 3 ? "negative" : "neutral",
    reading: verdict || "Hình dạng của lợi suất ngày",
    blocks: [
      what(about),
      ...text(verdict ? `${verdict}. Mô phỏng rủi ro lấy mẫu từ lịch sử nên không phụ thuộc giả định này.` : ""),
      ...(daily.length > 1 ? [{ kind: "chart", title: "Phân bố lợi suất ngày (% số phiên)", chart: histogram(daily, "Phân bố lợi suất ngày", undefined, normal), legend: normal && [{ c: "negative", text: "Phiên giảm" }, { c: "primary", text: "Phiên tăng" }, { c: "accent", text: "Đường chuẩn cùng trung bình và độ lệch chuẩn" }] } as Block] : []),
      ...readings([
        { name: "Độ lệch", value: num(skew), reading: skew == null ? "" : skew < -0.3 ? "Phiên giảm sâu nổi bật hơn phiên tăng mạnh" : skew > 0.3 ? "Phiên tăng mạnh nổi bật hơn phiên giảm sâu" : "Hai chiều tăng và giảm khá cân đối" },
        { name: "Độ nhọn vượt chuẩn", value: num(kurt), reading: kurt == null ? "" : kurt > 1 ? "Phiên biến động cực mạnh xảy ra nhiều hơn phân phối chuẩn" : "Đuôi phân phối gần với phân phối chuẩn" },
        { name: "Jarque–Bera", value: num(m.jarque_bera), reading: jb == null ? "Thống kê kiểm định phân phối chuẩn" : `${p3(jb)}; ${jb < 0.05 ? "lợi suất không theo phân phối chuẩn" : "chưa bác bỏ được phân phối chuẩn"}` },
        { name: "Trong 1 độ lệch chuẩn", value: pct(m.within_1sigma), reading: "Phân phối chuẩn: 68,3%" },
        { name: "Trong 2 độ lệch chuẩn", value: pct(m.within_2sigma), reading: "Phân phối chuẩn: 95,4%" },
        { name: "Trong 3 độ lệch chuẩn", value: pct(m.within_3sigma), reading: "Phân phối chuẩn: 99,7%" },
      ]),
    ],
  };
}

function arima(d: Data, sessions: number | null): Draft {
  const id = "arima", title = "ARIMA", about = "Kiểm tra lợi suất các phiên trước có giúp đoán phiên sau hay không. Chỉ để chẩn đoán, không tham gia điểm số.";
  const m = d.mod("arima"), ac = obj(d.mod("ac").autocorr);
  const lags = Object.keys(ac)
    .flatMap((k) => (isNum(ac[k]) ? [{ lag: Number(k.split("_")[1]), value: ac[k] as number }] : []))
    .sort((a, b) => a.lag - b.lag);
  const order = Array.isArray(m.order) ? m.order.join(", ") : null, next = n(m.next_return_forecast), adf = n(m.adf_p);
  if (!lags.length && order == null) return absent(d, id, title, about, "arima", "ac");
  const band = sessions ? 1.96 / Math.sqrt(sessions) : null;
  const beyond = band == null ? [] : lags.filter((l) => Math.abs(l.value) > band);
  const path = Array.isArray(m.forecast_path) ? m.forecast_path.filter(isNum) : [];
  const coefficients = Array.isArray(m.coefficients) ? m.coefficients.filter(isNum) : [];
  const failed = whyMissing(d, "arima");
  const memory = band == null || !lags.length ? "" : beyond.length ? `Có ${beyond.length} trên ${lags.length} độ trễ vượt vùng nhiễu 95% (trễ ${list(beyond.map((l) => String(l.lag)))}). Với ${lags.length} phép thử, một độ trễ vượt ngưỡng vẫn có thể do ngẫu nhiên.` : "Không độ trễ nào vượt vùng nhiễu 95%, nên chuỗi giá đã qua gần như không giúp đoán phiên kế tiếp.";
  return {
    id,
    title,
    result: order == null ? `${beyond.length}/${lags.length} độ trễ` : `(${order})`,
    reading: order == null ? "Mô hình ARIMA không có kết quả; chỉ có tự tương quan" : next == null ? "Quan hệ giữa các phiên liên tiếp" : `Dự báo phiên kế tiếp ${signedPct(next, 2)}, không tham gia điểm số`,
    blocks: [
      what(about),
      ...text(order == null ? `Mô hình ARIMA không có kết quả trong lần phân tích này${failed ? `: ${failed}` : ""}. Phần dưới chỉ có tự tương quan của lợi suất.` : ""),
      ...text(memory),
      ...columns(
        lags.length
          ? [{
              kind: "chart",
              title: "Tự tương quan lợi suất theo độ trễ (phiên)",
              chart: autocorrelation(lags, band),
              legend: [{ c: "primary", text: "Trong vùng nhiễu" }, ...(beyond.length ? [{ c: "accent" as const, text: "Vượt vùng nhiễu" }] : []), ...(band == null ? [] : [{ c: "muted" as const, text: `Đường đứt: ±${num(band)}` }])],
            }]
          : [],
        path.length > 1 && m.sigma == null ? [{ kind: "chart", title: "Lợi suất cộng dồn theo ARIMA", chart: pathLine(path, "Dự báo ARIMA", 2) }] : [],
      ),
      ...readings([
        order != null && { name: "Bậc (p, d, q)", value: `(${order})`, reading: "Cấu hình có AIC thấp nhất trong các cấu hình đã thử" },
        coefficients.length > 0 && { name: "Hằng số", value: num(coefficients[0], 6), reading: "Lợi suất nền của mỗi phiên trong mô hình" },
        coefficients.length > 1 && { name: "Hệ số tự hồi quy", value: coefficients.slice(1).map((v) => num(v, 3)).join("; "), reading: "Gần 0 nghĩa là phiên trước hầu như không ảnh hưởng phiên sau" },
        { name: "Sigma phần dư", value: pct(m.sigma, 2), reading: "Phần dao động mỗi phiên mô hình không giải thích được" },
        { name: "AIC", value: num(m.aic, 1), reading: isNum(m.bic) ? `BIC ${num(m.bic, 1)}; dùng để so các cấu hình với nhau` : "Dùng để so các cấu hình với nhau" },
        { name: "Tính dừng (ADF)", value: p3(adf), reading: adf == null ? "" : adf < 0.05 ? "Chuỗi lợi suất dừng, dùng được cho mô hình chuỗi thời gian" : "Chưa đủ bằng chứng chuỗi lợi suất dừng, kết quả kém tin cậy" },
        { name: "Dự báo phiên kế tiếp", value: signedPct(next, 2), reading: path.length ? `Cộng dồn ${path.length} phiên: ${signedPct(path[path.length - 1], 2)}` : "Không tham gia điểm số" },
      ]),
    ],
  };
}

function garch(d: Data): Draft {
  const id = "garch", title = "GARCH", about = "Ước lượng biến động thay đổi theo thời gian: hiện cao hay thấp và cú sốc tắt nhanh hay chậm.";
  const m = d.mod("garch"), v = d.mod("vol"), now = n(m.conditional_vol_annualized), pers = n(m.persistence), ratio = n(v.vol_ratio);
  const vols = [
    { label: "10 phiên", value: n(v.vol_10) },
    { label: "20 phiên", value: n(v.vol_20) },
    { label: "60 phiên", value: n(v.vol_60) },
    { label: "GARCH hiện tại", value: now, strong: true },
  ].filter((x): x is { label: string; value: number; strong?: boolean } => x.value != null);
  if (now == null && !vols.length) return absent(d, id, title, about, "garch", "vol");
  const path = Array.isArray(m.vol_forecast_path) ? m.vol_forecast_path.filter(isNum) : [];
  const failed = whyMissing(d, "garch");
  const trend = ratio == null ? "" : ratio >= 1.2 ? "đang tăng" : ratio <= 0.8 ? "đang lắng xuống" : "gần mức thường gặp";
  return {
    id,
    title,
    result: now == null ? pct(vols[vols.length - 1].value) : pct(now),
    reading: now == null ? "Mô hình GARCH không có kết quả; đây là biến động lịch sử" : trend ? `Biến động quy năm, ${trend}` : "Biến động quy năm hiện tại",
    tone: ratio != null && ratio >= 1.2 ? "negative" : undefined,
    blocks: [
      what(about),
      ...text(now == null ? `Mô hình GARCH không có kết quả trong lần phân tích này${failed ? `: ${failed}` : ""}. Phần dưới chỉ có biến động lịch sử.` : ""),
      ...text(ratio == null ? "" : `Biến động 10 phiên bằng ${num(ratio)} lần mức 60 phiên, tức là ${trend}.`),
      ...columns(
        vols.length > 1 ? [{ kind: "chart", title: "Biến động quy năm", chart: pctBars(vols, vols.map((x) => `${x.label} ${pct(x.value)}`).join("; ")) }] : [],
        path.length > 1 ? [{ kind: "chart", title: "Biến động ngày dự báo", chart: pathLine(path, "Biến động ngày dự báo", 2) }] : [],
      ),
      ...readings([
        { name: "Biến động ngày hiện tại", value: pct(m.conditional_vol_daily, 2), reading: isNum(m.forecast_vol_daily) ? `Phiên kế tiếp ${pct(m.forecast_vol_daily, 2)}` : "Theo mô hình GARCH(1,1)" },
        { name: "Alpha (α)", value: num(m.alpha, 3), reading: "Mức phản ứng với cú sốc của phiên vừa qua" },
        { name: "Beta (β)", value: num(m.beta, 3), reading: "Phần biến động cũ còn giữ lại" },
        { name: "Độ dai dẳng (α + β)", value: num(pers), reading: pers == null ? "" : `${pers >= 0.9 ? "Cú sốc biến động tắt chậm" : "Cú sốc biến động tắt khá nhanh"}${isNum(m.half_life) ? `, giảm một nửa sau khoảng ${num(m.half_life, 1)} phiên` : ""}` },
        { name: "Omega (ω)", value: num(m.omega, 6), reading: "Phần phương sai cố định cộng vào mỗi phiên" },
        { name: "Log-likelihood", value: num(m.log_likelihood, 1), reading: "Độ khớp của mô hình, chỉ so được trong cùng dữ liệu" },
        { name: "Biến động 10/60 phiên", value: ratio == null ? DASH : `${num(ratio)} lần`, reading: "Trên 1 là gần đây dao động mạnh hơn nền" },
      ]),
    ],
  };
}

function hmm(d: Data): Draft {
  const id = "hmm", title = "HMM", about = "Nhận diện cổ phiếu đang ở pha tăng, đi ngang hay giảm.";
  const m = d.mod("hmm"), state = STATES[s(m.state)], probs = obj(m.probabilities);
  if (!state) return absent(d, id, title, about, "hmm");
  const timeline = rows(d.research.regime).flatMap((r) => (s(r.date) && STATES[s(r.state)] ? [{ date: s(r.date), state: s(r.state) }] : []));
  const share = (key: string) => timeline.filter((x) => x.state === key).length / timeline.length;
  const fitted = isNum(probs.BULL) || isNum(probs.SIDEWAY) || isNum(probs.BEAR);
  return {
    id,
    title,
    result: state.text,
    tone: state.tone,
    reading: fitted ? "Trạng thái theo mô hình HMM" : "Xác định bằng MA20, MA50 và lợi suất 20 phiên",
    blocks: [
      what(about),
      { kind: "text", text: `${d.symbol} đang ở trạng thái ${state.text.toLowerCase()}. ${fitted ? "" : "Trạng thái này lấy từ vị trí giá so với MA20, MA50 và lợi suất 20 phiên. Lần phân tích này không chạy mô hình HMM đầy đủ, nên không có xác suất trạng thái."}`.trim() },
      ...(timeline.length > 1
        ? [{
            kind: "chart",
            title: `Trạng thái theo phiên, ${timeline.length} phiên gần nhất`,
            chart: regimeStrip(timeline),
            legend: [
              { c: "positive", text: `Pha tăng ${pct(share("BULL"), 0)}` },
              { c: "neutral", text: `Đi ngang ${pct(share("SIDEWAY"), 0)}` },
              { c: "negative", text: `Pha giảm ${pct(share("BEAR"), 0)}` },
            ],
          } as Block]
        : []),
      ...readings([
        { name: "Xác suất pha tăng", value: pct(probs.BULL), reading: "Độ tin cậy khi nhận diện trạng thái, không phải xác suất lãi" },
        { name: "Xác suất đi ngang", value: pct(probs.SIDEWAY), reading: "Như trên" },
        { name: "Xác suất pha giảm", value: pct(probs.BEAR), reading: "Như trên" },
      ]),
    ],
  };
}

function technical(d: Data): Draft {
  const id = "technical", title = "Kỹ thuật", about = "Đọc xu hướng 20 phiên, dòng tiền theo giá và khối lượng, vùng hỗ trợ và kháng cự.";
  const trend = d.mod("trend"), flow = d.mod("flow"), sr = d.mod("sr");
  const er = n(trend.efficiency_ratio_20), cmf = n(flow.cmf_20), slope = n(trend.slope_annualized_pct);
  if (er == null && cmf == null && !isNum(sr.support) && !isNum(sr.resistance)) return absent(d, id, title, about, "trend", "flow", "sr");
  const direction = trend.direction === "UP" ? "đi lên" : trend.direction === "DOWN" ? "đi xuống" : "đi ngang";
  const clean = er == null ? "" : er >= 0.6 ? "Giá đi gần như một đường thẳng" : er >= 0.3 ? "Giá có hướng, còn nhiễu" : "Giá giằng co, xu hướng chưa rõ";
  const gap = (price: number) => (d.close ? `Cách giá đóng cửa ${signedPct(price / d.close - 1)}; ` : "");
  return {
    id,
    title,
    result: er == null ? `CMF ${num(cmf)}` : capitalize(direction),
    tone: er == null ? undefined : trend.direction === "UP" ? "positive" : trend.direction === "DOWN" ? "negative" : "neutral",
    reading: clean || "Dòng tiền theo giá và khối lượng",
    blocks: [
      what(about),
      ...text(er == null ? "" : `Đường xu hướng 20 phiên ${direction}. ${clean}.`),
      ...readings([
        { name: "Hệ số hiệu quả 20 phiên", value: num(er), reading: clean },
        { name: "R² đường xu hướng", value: num(trend.r_squared), reading: "Phần biến động 20 phiên mà đường xu hướng giải thích được, từ 0 đến 1" },
        { name: "Độ dốc quy năm", value: slope == null ? DASH : `${slope > 0 ? "+" : ""}${num(slope, 1)}%`, tone: plus(slope), reading: "Tốc độ của đường xu hướng 20 phiên nếu kéo dài một năm, không phải dự báo" },
        { name: "Dòng tiền CMF 20", value: num(cmf), tone: cmf != null && Math.abs(cmf) >= 0.05 ? plus(cmf) : undefined, reading: cmf == null ? "" : Math.abs(cmf) < 0.05 ? "Mua và bán gần cân bằng" : cmf > 0 ? "Khối lượng tập trung ở phiên đóng cửa gần mức cao" : "Khối lượng tập trung ở phiên đóng cửa gần mức thấp" },
        isNum(sr.support) && { name: "Hỗ trợ gần nhất", value: vnd(sr.support), reading: capitalize(`${gap(sr.support)}đáy gần nhất dưới giá trong 120 phiên`) },
        isNum(sr.resistance) && { name: "Kháng cự gần nhất", value: vnd(sr.resistance), reading: capitalize(`${gap(sr.resistance)}đỉnh gần nhất trên giá trong 120 phiên`) },
      ]),
    ],
  };
}

function directionalAlpha(d: Data): Draft {
  const id = "directional_alpha", title = "Alpha", about = "Tìm lợi thế có hướng: động lượng, cấu trúc chuỗi giá, khả năng quay về trung bình và sức mạnh so với VN-Index.";
  const mom = d.mod("momentum_alpha"), hurst = d.mod("hurst"), mr = d.mod("mean_reversion"), alpha = d.mod("alpha");
  const score = n(mom.score), h = n(hurst.hurst), z = n(mr.z_vs_ma20_atr), beta = n(alpha.beta), rs10 = n(alpha.rs_10d), rs20 = n(alpha.rs_20d), jensen = n(alpha.jensen_alpha_daily);
  if (score == null && h == null && z == null && rs20 == null) return absent(d, id, title, about, "momentum_alpha", "hurst", "mean_reversion", "alpha");
  const versus = (v: number | null) => (v == null ? "" : v > 0 ? "Cổ phiếu tăng nhiều hơn hoặc giảm ít hơn chỉ số" : v < 0 ? "Cổ phiếu tăng ít hơn hoặc giảm nhiều hơn chỉ số" : "Ngang với chỉ số");
  // The engine decides which models vote; module 09 lists the same voters.
  const votes = rows(d.agreement.voters).some((v) => v.model === "conditional_mean_reversion" && v.available !== false && (n(v.weight) ?? 0) > 0);
  return {
    id,
    title,
    result: score == null ? signedPct(rs20) : `Động lượng ${num(score)}`,
    tone: plus(score ?? rs20),
    reading: rs20 == null ? "Thiếu dữ liệu VN-Index để so sánh" : `${rs20 >= 0 ? "Hơn" : "Kém"} VN-Index ${num(Math.abs(rs20) * 100, 1)} điểm phần trăm sau 20 phiên`,
    blocks: [
      what(about),
      ...text(rs20 == null ? "Không có dữ liệu VN-Index để so sánh sức mạnh tương đối trong lần phân tích này." : `So với VN-Index, cổ phiếu ${rs20 >= 0 ? "hơn" : "kém"} ${num(Math.abs(rs20) * 100, 1)} điểm phần trăm sau 20 phiên${rs10 != null ? ` và ${rs10 >= 0 ? "hơn" : "kém"} ${num(Math.abs(rs10) * 100, 1)} điểm sau 10 phiên` : ""}.`),
      ...readings([
        { name: "Động lượng", value: num(score), tone: plus(score), reading: `Thang −1 đến +1, đã chia cho biến động${isNum(mom.proj_pct_10) ? `; dự phóng 10 phiên ${signedPct(mom.proj_pct_10)}` : ""}` },
        { name: "Chỉ số Hurst", value: num(h), reading: "Trên mẫu ngắn thường vượt 0,5 cả khi giá đi ngẫu nhiên; không dùng để kết luận xu hướng" },
        { name: "Khoảng cách tới MA20", value: z == null ? DASH : `${num(z)} ATR`, reading: z == null ? "" : `${Math.abs(z) > 1.5 ? "Giá đã lệch xa trung bình 20 phiên" : "Giá còn gần trung bình 20 phiên"}; mô hình hồi quy ${votes ? `có tham gia dự báo chung, dự phóng ${signedPct(mr.proj_pct_10)}` : "không tham gia dự báo chung"}` },
        { name: "Chênh lệch VN-Index 10 phiên", value: signedPct(rs10), tone: plus(rs10), reading: versus(rs10) },
        { name: "Chênh lệch VN-Index 20 phiên", value: signedPct(rs20), tone: plus(rs20), reading: versus(rs20) },
        { name: "Beta", value: num(beta), reading: beta == null ? "" : Math.abs(beta) < 0.2 ? "Hầu như không đi theo VN-Index" : `VN-Index đổi 1% thì cổ phiếu đổi khoảng ${num(Math.abs(beta))}% ${beta > 0 ? "cùng" : "ngược"} chiều` },
        { name: "Alpha Jensen mỗi ngày", value: signedPct(jensen, 3), tone: plus(jensen), reading: "Phần lợi suất không giải thích được bằng beta, đã qua" },
        { name: "LightGBM so sánh các mã", value: "Không dùng", reading: "Hệ thống chấm từng mã riêng, không so chéo với các mã khác" },
        { name: "Alpha tổng hợp", value: signedPct(alpha.alpha_composite), tone: plus(n(alpha.alpha_composite)), reading: "Bình quân chênh lệch 10 và 20 phiên, dùng để chấm điểm" },
      ]),
    ],
  };
}

function context(d: Data): Draft {
  const id = "context", title = "Thị trường & ngành", about = "Đặt cổ phiếu trong bối cảnh VN-Index. Trạng thái chỉ số nhân thẳng vào điểm tổng hợp.";
  const regime = REGIMES[s(d.index.regime)], sector = s(obj(d.deep.sector).name);
  const noSector = sector ? [] : [{ kind: "note", text: "Báo cáo chưa có dữ liệu ngành, nên không so sánh với nhóm cùng ngành." } as Block];
  if (!regime) { const draft = absent(d, id, title, about, "index"); return { ...draft, blocks: [...draft.blocks, ...noSector] }; }
  const factor = n(d.final.regime_multiplier);
  const ma = (v: unknown) => (isNum(v) ? num(v, 1) : DASH);
  return {
    id,
    title,
    result: regime.text,
    tone: regime.tone,
    reading: factor == null ? "Trạng thái VN-Index" : `Nhân điểm với ${num(factor)}`,
    blocks: [
      what(about),
      {
        kind: "kpis",
        items: [
          { label: "VN-Index", value: regime.text, tone: regime.tone, note: factor == null ? undefined : `Hệ số nhân điểm ${num(factor)}` },
          { label: "1 phiên", value: signedPct(d.index.ret_1d), tone: plus(n(d.index.ret_1d)) },
          { label: "5 phiên", value: signedPct(d.index.ret_5d), tone: plus(n(d.index.ret_5d)) },
          { label: "20 phiên", value: signedPct(d.index.ret_20d), tone: plus(n(d.index.ret_20d)) },
        ],
      },
      ...readings([
        { name: "MA20 của VN-Index", value: ma(d.index.ma20), reading: "Trung bình 20 phiên, điểm" },
        { name: "MA50 của VN-Index", value: ma(d.index.ma50), reading: isNum(d.index.ma20) && isNum(d.index.ma50) ? (d.index.ma20 > d.index.ma50 ? "MA20 nằm trên MA50" : "MA20 nằm dưới MA50") : "Trung bình 50 phiên, điểm" },
      ]),
      ...noSector,
    ],
  };
}

function agreement(d: Data): Draft {
  const id = "agreement", title = "Đồng thuận", about = "Ghép các mô hình có hướng thành một dự báo và đo xem bao nhiêu mô hình thật sự tham gia.";
  const a = d.agreement, forecast = n(a.forecast_ret), net = n(a.net_forecast_ret), active = n(a.active_models) ?? 0;
  if (forecast == null) return absent(d, id, title, about, "momentum_alpha", "mean_reversion");
  const voters = rows(a.voters).filter((v) => VOTERS[s(v.model)] && v.available !== false);
  const timing = { READY: "Sẵn sàng", WATCH: "Theo dõi", BLOCKED: "Bị chặn" }[s(a.timing)];
  return {
    id,
    title,
    result: signedPct(forecast),
    tone: plus(forecast),
    reading: `Dự báo ${d.horizon} phiên trước phí, từ ${active} mô hình`,
    blocks: [
      what(about),
      {
        kind: "text",
        text: `${active === 1 ? "Chỉ có một mô hình tham gia, nên không đo được mức đồng thuận" : `${active} mô hình tham gia`}. Dự báo ${signedPct(forecast)} trước phí${net == null ? "" : `, ${signedPct(net)} sau phí`}. ${a.signal_strong === true ? "Các mô hình đồng thuận đủ mạnh ở chiều tăng." : "Chưa đủ để coi là tín hiệu mạnh."}${d.validated ? " Kiểm định 2023–2026 cho thấy thành phần dự báo này gần như không có khả năng xếp hạng cổ phiếu, nên nó chỉ chiếm 10% điểm số." : ""}`,
      },
      ...(voters.length
        ? [{
            kind: "table",
            columns: [{ label: "Mô hình", width: 40 }, { label: "Hướng", width: 20 }, { label: "Dự báo", align: "right", width: 20 }, { label: "Trọng số", align: "right", width: 20 }],
            rows: voters.map((v) => [VOTERS[s(v.model)], isNum(v.direction) ? (v.direction > 0 ? "Tăng" : v.direction < 0 ? "Giảm" : "Không rõ") : DASH, cell(signedPct(v.forecast_ret), plus(n(v.forecast_ret))), num(v.weight)]),
          } as Block]
        : []),
      ...readings([
        active >= 2 && { name: "Đồng thuận", value: pct(a.agreement, 0), reading: "Tỷ trọng các mô hình cùng hướng với dự báo chung" },
        { name: "Độ phủ", value: pct(a.coverage, 0), reading: "Số mô hình tham gia trên hai mô hình có thể tham gia" },
        { name: "Mức ủng hộ", value: pct(a.support, 0), reading: "Đồng thuận nhân độ phủ, dùng để chấm điểm" },
        timing != null && { name: "Thời điểm", value: timing, reading: s(a.timing) === "BLOCKED" ? "Dự báo không ở chiều tăng, hoặc bối cảnh thị trường không cho phép" : "Theo hướng dự báo và bối cảnh thị trường" },
      ]),
    ],
  };
}

function monteCarlo(d: Data): Draft {
  const id = "simulation_risk", title = "Monte Carlo", about = "Mô phỏng nhiều đường giá từ chính biến động đã qua của cổ phiếu để đo rủi ro, không để đoán chiều giá.";
  const low = n(d.sim.return_p05), high = n(d.sim.return_p95), loss = n(d.sim.lock_risk_prob_loss_gt_3pct);
  if (low == null || high == null) return absent(d, id, title, about, "simulation_risk");
  const path = widenedCone(d.research.cone, d.sim), last = path[path.length - 1];
  const terminal = bins(d.research.terminal_distribution), metrics = obj(d.research.risk_metrics), var95 = n(metrics.var_95);
  const sims = n(d.sim.sims), scale = n(d.sim.band_scale);
  const price = (r: number) => (d.close == null ? DASH : vnd(d.close * (1 + r)));
  const cases = last
    ? ([["Cận dưới dải 90%", last.p05], ["Phân vị 25%", last.p25], ["Trung vị", last.p50], ["Phân vị 75%", last.p75], ["Cận trên dải 90%", last.p95]] as const)
    : ([["Cận dưới dải 90%", low], ["Trung vị", n(d.sim.return_p50) ?? 0], ["Cận trên dải 90%", high]] as const);
  return {
    id,
    title,
    result: loss == null ? `${signedPct(low)} / ${signedPct(high)}` : pct(loss),
    tone: loss == null ? undefined : loss >= 0.33 ? "negative" : loss >= 0.2 ? "neutral" : "positive",
    reading: loss == null ? `Dải 90% sau ${d.horizon} phiên` : `Kịch bản giảm hơn 3% sau ${d.horizon} phiên; dải 90% từ ${signedPct(low)} đến ${signedPct(high)}`,
    blocks: [
      what(about),
      {
        kind: "text",
        text: `${sims ? `${num(sims, 0)} đường giá` : "Các đường giá"} được mô phỏng cho ${d.horizon} phiên, mỗi phiên bị chặn theo biên độ ${pct(d.sim.price_limit_pct, 0)}. ${scale && scale !== 1 ? `Dải dự báo đã giãn ${num(scale)} lần theo kiểm định lịch sử để không quá hẹp so với thực tế.` : ""}`.trim(),
      },
      ...(path.length
        ? [{
            kind: "chart",
            title: "Lợi suất tích luỹ theo phiên",
            chart: cone(path),
            legend: [{ c: "accent", text: "Trung vị" }, { c: "primary", text: "Vùng đậm: 50% kịch bản ở giữa; vùng nhạt: dải dự báo 90%, đã giãn theo kiểm định" }],
          } as Block]
        : []),
      ...columns(
        [{
          kind: "table",
          columns: [{ label: `Kịch bản sau ${d.horizon} phiên`, width: 48 }, { label: "Lợi suất", align: "right", width: 24 }, { label: "Giá (đồng)", align: "right", width: 28 }],
          rows: cases.map(([name, r]): Cell[] => [name, cell(signedPct(r), plus(r)), price(r)]),
        }],
        terminal.length > 1
          ? [{ kind: "chart", title: "Lợi suất cuối kỳ, trước khi giãn dải (% kịch bản)", chart: histogram(terminal, `Phân bố lợi suất sau ${d.horizon} phiên`, var95 != null && var95 < 0 ? { value: var95, name: "VaR 95%" } : undefined) }]
          : [],
      ),
      ...readings([
        { name: "Kịch bản giảm hơn 3%", value: pct(loss), reading: `Đo ở phiên thứ ${d.horizon}, chưa tính phí; không phải rủi ro khi chờ cổ phiếu về` },
        { name: "VaR 95%", value: signedPct(var95), reading: "5% kịch bản xấu nhất giảm từ mức này trở lên, trước khi giãn dải" },
        { name: "CVaR 95%", value: signedPct(metrics.cvar_95), reading: "Mức giảm bình quân của nhóm 5% kịch bản xấu nhất" },
        { name: "Biến động ngày dùng để mô phỏng", value: pct(d.sim.vol_daily, 2), reading: s(d.sim.innovations).startsWith("garch") ? "Lấy từ GARCH, mẫu lịch sử đã lọc" : "Lấy từ mẫu lịch sử" },
        { name: "Xu hướng nền mỗi ngày", value: signedPct(d.sim.drift_daily_shrunk, 3), reading: "Đã kéo mạnh về 0 để không phóng đại quá khứ" },
      ]),
    ],
  };
}

function costs(d: Data): Draft {
  const id = "costs", title = "Chi phí", about = "Trừ phí, thuế và trượt giá khỏi dự báo để biết còn lại bao nhiêu.";
  const c = d.cost, total = n(c.roundtrip_bps), net = n(d.agreement.net_forecast_ret), gross = n(d.agreement.forecast_ret);
  if (total == null) return absent(d, id, title, about);
  const rate = (bps: unknown) => (isNum(bps) ? pct(bps / 10_000, 2) : DASH);
  return {
    id,
    title,
    result: rate(total),
    reading: net == null ? "Tổng một vòng mua và bán" : `Một vòng mua bán; dự báo còn ${signedPct(net)} sau phí`,
    blocks: [
      what(about),
      {
        kind: "kpis",
        items: [
          { label: "Tổng mua và bán", value: rate(total) },
          { label: "Phí môi giới, mỗi chiều", value: rate(c.commission_bps_per_side) },
          { label: "Thuế bán", value: rate(c.sell_tax_bps) },
          { label: "Trượt giá ước tính, mỗi chiều", value: rate(c.slippage_bps_per_side) },
        ],
      },
      ...readings([
        { name: "Dự báo trước phí", value: signedPct(gross, 2), tone: plus(gross), reading: `Dự báo ${d.horizon} phiên của các mô hình có hướng` },
        { name: "Dự báo sau phí", value: signedPct(net, 2), tone: plus(net), reading: net == null ? "" : net > 0 ? "Còn dương sau phí, chưa bảo đảm có lãi" : "Không còn dương sau phí" },
      ]),
    ],
  };
}

function tradePlan(d: Data): Draft {
  const id = "trade_plan", title = "Kế hoạch vị thế", about = "Dừng lỗ và mục tiêu tính theo biên độ dao động ATR. Chỉ là kế hoạch có điều kiện, chưa được kiểm định sau phí.";
  const p = d.plan, sr = d.mod("sr");
  if (!Object.keys(p).length) return absent(d, id, title, about);
  if (!d.planValid) {
    const why = PLAN_REASONS[s(p.reason)];
    return {
      id,
      title,
      result: "Không có",
      reading: why ? capitalize(why) : "Không đạt điều kiện ở phiên này",
      blocks: [
        what(about),
        { kind: "text", text: `Không có kế hoạch giá đạt điều kiện ở phiên này${why ? `: ${why}` : ""}. Báo cáo vì vậy không nêu giá vào, dừng lỗ, mục tiêu hay khối lượng.` },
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
  // Position size appears only once the model reaches its entry conditions.
  const waiting = d.action !== ACTIONS.BUY_NOW;
  return {
    id,
    title,
    result: `Dừng lỗ ${signedPct(p.stop_pct)}`,
    reading: `Mục tiêu xa ${signedPct(p.target_pct)}; ${waiting ? "chỉ để tham khảo" : "mô hình đủ điều kiện"}`,
    blocks: [
      what(about),
      {
        kind: "text",
        text: `${waiting ? `Kế hoạch đạt điều kiện của mô phỏng, nhưng chưa được kiểm định sau phí và mô hình ${d.action ? `đang ở trạng thái “${d.action.text}”` : "chưa có kết luận"}. Các mức dưới đây để tham khảo, chưa phải tín hiệu vào lệnh, và báo cáo không nêu khối lượng.` : "Kế hoạch đạt điều kiện của mô phỏng; chưa được kiểm định sau phí."} Giá vào là giá đóng cửa phiên ${day(d.session)}.`,
      },
      ...(levels.length > 1
        ? [{ kind: "chart", title: "Các mức giá (đồng)", chart: priceLadder(levels), legend: [{ c: "negative", text: "Vùng lỗ" }, { c: "positive", text: "Vùng lãi" }, { c: "neutral", text: "Hỗ trợ, kháng cự" }] } as Block]
        : []),
      ...readings([
        { name: "Dừng lỗ", value: vnd(stop), tone: "negative", reading: `${signedPct(p.stop_pct)} so với giá vào, bằng ${num(p.stop_atr_multiple, 1)} lần ATR 14 phiên (${vnd(p.atr14)} đồng)` },
        tp1 != null && d.close != null && { name: "Mục tiêu 1", value: vnd(tp1), tone: "positive", reading: `${signedPct(tp1 / d.close - 1)} so với giá vào, mốc chốt một phần` },
        { name: tp1 != null ? "Mục tiêu 2" : "Mục tiêu", value: vnd(tp2), tone: "positive", reading: `${signedPct(p.target_pct)} so với giá vào, bằng ${num(p.target_atr_multiple, 1)} lần ATR` },
        { name: "Lãi trên lỗ", value: isNum(p.reward_risk) ? `${num(p.reward_risk)} lần` : DASH, reading: "Khoảng cách tới mục tiêu xa nhất chia cho khoảng cách tới dừng lỗ, trước phí" },
        { name: "Chi phí một vòng", value: isNum(p.cost_atr) ? `${num(p.cost_atr)} ATR` : DASH, reading: "Giá phải đi thêm chừng này theo hướng có lợi mới hoà phí" },
        !waiting && { name: "Khối lượng", value: `${num(p.quantity_shares, 0)} cp`, reading: `${vndShort(value)} đồng${account && value != null ? `, bằng ${pct(value / account)} vốn tham chiếu ${vndShort(account)}, không phải vốn của bạn` : ""}` },
        !waiting && { name: "Lỗ ước tính nếu dừng lỗ", value: `${vndShort(risk)}`, reading: `${account && risk != null ? `${pct(risk / account, 2)} vốn tham chiếu` : "Theo vốn tham chiếu"}, chưa tính phí và trượt giá` },
      ]),
      { kind: "note", text: `Cổ phiếu về tài khoản sau T+2, nên lệnh dừng lỗ có thể không thực hiện được trong ${num(p.min_hold_sessions, 0)} phiên đầu. Biên độ và bước giá tính theo quy tắc ${s(p.tick_assumption) || "HOSE"}.` },
    ],
  };
}

function liquidity(d: Data): Draft {
  const id = "liquidity", title = "Thanh khoản", about = "Xem cổ phiếu có đủ giao dịch để mua và bán gần giá mong muốn không.";
  const l = d.liquidity, adv = n(l.adv20_vnd), ok = l.meets_min_adv20;
  if (adv == null) return absent(d, id, title, about);
  return {
    id,
    title,
    result: `${vndShort(adv)} đồng`,
    tone: ok === false ? "negative" : ok === true ? "positive" : undefined,
    reading: `Mỗi phiên${s(l.tier) ? `, nhóm ${s(l.tier)} trên thang A–D` : ""}${ok === false ? "; dưới mức tối thiểu" : ""}`,
    blocks: [
      what(about),
      ...readings([
        { name: "Giá trị giao dịch 20 phiên", value: vndShort(adv), reading: "Đồng, bình quân mỗi phiên" },
        s(l.tier) !== "" && { name: "Nhóm thanh khoản", value: s(l.tier), reading: "A từ 50 tỷ, B từ 20 tỷ, C từ 5 tỷ, D dưới 5 tỷ đồng mỗi phiên" },
        { name: "Trượt giá ước tính", value: isNum(l.slippage_bps_per_side) ? pct(l.slippage_bps_per_side / 10_000, 2) : DASH, reading: "Mỗi chiều mua hoặc bán, theo nhóm thanh khoản" },
        typeof ok === "boolean" && { name: "Ngưỡng tối thiểu 5 tỷ", value: ok ? "Đạt" : "Chưa đạt", tone: ok ? "positive" : "negative", reading: ok ? "Lệnh lớn vẫn có thể khó khớp đủ" : "Có thể khó bán đúng giá" },
      ]),
    ],
  };
}

export function missingComponents(d: Data): string[] {
  return Object.entries(obj(d.deep.component_errors)).map(([id, why]) => `${COMPONENTS[id] ?? "một thành phần"}${COMPONENT_REASONS[s(why)] ? ` (${COMPONENT_REASONS[s(why)]})` : ""}`);
}

function dataQuality(d: Data, sessions: number | null, end: unknown): Draft {
  const id = "data_quality", title = "Dữ liệu", about = "Chấm dữ liệu đầu vào, không chấm cổ phiếu.";
  const q = d.quality, score = n(q.score);
  if (score == null && sessions == null) return absent(d, id, title, about);
  const issues = [...new Set(rows(q.deductions).map((x) => DATA_ISSUES[s(x.code)] ?? "Có điểm bị trừ khi kiểm tra chất lượng dữ liệu"))];
  const missing = missingComponents(d), start = d.research.start;
  return {
    id,
    title,
    result: score == null ? DASH : `${num(score, 0)}/100`,
    tone: score == null ? undefined : q.status === "FAIL" ? "negative" : score >= 80 ? "positive" : "neutral",
    reading: issues.length ? issues[0] : `${num(sessions, 0)} nến ngày, không có điểm trừ`,
    blocks: [
      what(about),
      {
        kind: "table",
        columns: [{ label: "Mục", width: 27 }, { label: "Nội dung", width: 73 }],
        rows: [
          ["Dữ liệu", `${num(sessions, 0)} nến ngày${s(start) ? `, từ ${day(start)} đến ${day(end)}` : `, đến ${day(end)}`}`],
          ["Điểm chất lượng", `${num(score, 0)}/100${q.status === "FAIL" ? ", không đạt kiểm tra" : ""}`],
          ["Điểm trừ", issues.length ? issues.join(". ") : "Không có"],
          ["Thành phần thiếu", missing.length ? capitalize(missing.join("; ")) : "Không có"],
          ["Phiên bản mô hình", s(d.deep.policy) || DASH],
        ],
      },
    ],
  };
}

/** Where each scoring factor reads its input; without it the engine scores the factor at 50. */
const FACTOR_INPUT: Record<string, (d: Data) => unknown> = {
  sharpe: (d) => d.mod("stats").sharpe,
  cmf: (d) => d.mod("flow").cmf_20,
  trend_quality: (d) => d.mod("trend").efficiency_ratio_20,
  alpha_composite: (d) => d.mod("alpha").alpha_composite,
  hmm_regime: (d) => d.mod("hmm").state,
  lock_safety: (d) => d.sim.lock_risk_prob_loss_gt_3pct,
  vol_regime: (d) => d.mod("vol").vol_ratio,
  distribution_quality: (d) => d.mod("dist").reject_count,
  forecast_ret: (d) => d.agreement.forecast_ret,
  forecast_conf: (d) => (d.agreement.forecast_ret == null ? null : d.agreement.support),
  liquidity: (d) => d.liquidity.tier,
  data_quality: (d) => d.quality.score,
};

export type Factor = { id: string; label: string; measures: string; value: number; weight: number; got: number; known: boolean };
export function scoringFactors(d: Data): Factor[] {
  const factors = obj(d.final.factors), weights = obj(d.final.weights);
  return Object.keys(FACTORS).flatMap((id) => {
    const value = n(factors[id]), weight = n(weights[id]);
    return value == null || weight == null ? [] : [{ id, ...FACTORS[id], value, weight, got: value * weight, known: FACTOR_INPUT[id](d) != null }];
  });
}

function decision(d: Data, change: Block[]): Draft {
  const id = "decision", title = "Quyết định", about = "Cộng 12 nhân tố theo trọng số, nhân với trạng thái VN-Index rồi đối chiếu các điều kiện của mô hình.";
  const parts = scoringFactors(d).sort((a, b) => b.weight - a.weight);
  if (!parts.length || d.score == null) return absent(d, id, title, about);
  const raw = parts.reduce((t, x) => t + x.got, 0), multiplier = n(d.final.regime_multiplier) ?? 1;
  const own = parts.filter((x) => x.id !== "data_quality");
  const lost = [...own].sort((a, b) => b.weight * (100 - b.value) - a.weight * (100 - a.value)).slice(0, 2);
  const best = own.filter((x) => x.value >= 70).sort((a, b) => b.got - a.got)[0];
  const lower = (x: Factor) => (x.id === "sharpe" ? x.label : x.label.charAt(0).toLowerCase() + x.label.slice(1));
  const guessed = parts.filter((x) => !x.known);
  return {
    id,
    title,
    result: `${num(d.score, 1)}/100`,
    tone: d.action?.tone,
    reading: d.action ? `Mô hình: ${d.action.text.toLowerCase()}` : "Chưa có kết luận",
    blocks: [
      what(about),
      {
        kind: "text",
        text: `${parts.length} nhân tố cộng lại được ${num(raw)} điểm. Nhân với hệ số thị trường ${num(multiplier)}${REGIMES[s(d.index.regime)] ? "" : " (thiếu VN-Index nên hệ số tạm lấy mức này)"} cho điểm cuối ${num(d.score, 1)}, làm tròn xuống. ${best ? `Điểm mạnh nhất là ${lower(best)}, đạt ${num(best.got, 1)} trên ${num(best.weight * 100, 0)} điểm. ` : ""}Phần điểm chưa đạt nhiều nhất nằm ở ${list(lost.map(lower))}.`,
      },
      ...change,
      {
        kind: "chart",
        title: "Điểm đạt được trên mức tối đa của từng nhân tố",
        chart: factorBars(parts.map((x) => ({ label: x.label, got: x.got, max: x.weight * 100 }))),
        legend: [{ c: "primary", text: "Điểm đạt được" }, { c: "track", text: "Mức tối đa" }],
      },
      {
        kind: "table",
        columns: [
          { label: "Nhân tố", width: 24 },
          { label: "Đo điều gì", width: 43 },
          { label: "Điểm 0–100", align: "right", width: 12 },
          { label: "Trọng số", align: "right", width: 10 },
          { label: "Đóng góp", align: "right", width: 11 },
        ],
        rows: parts.map((x) => [x.label, x.known ? x.measures : `${x.measures}. Thiếu dữ liệu, mô hình tạm tính ${num(x.value, 0)}`, num(x.value, 0), pct(x.weight, 0), cell(num(x.got, 1))]),
      },
      { kind: "note", text: `Điểm mô tả trạng thái hiện tại theo thang tuyệt đối, không phải xác suất tăng giá.${guessed.length ? ` ${guessed.length} nhân tố thiếu dữ liệu được mô hình tạm tính, không phải kết quả đo.` : ""}` },
    ],
  };
}

export type Reading = { good: string[]; bad: string[]; watch: string[] };
function commentary(d: Data, view: Reading): Draft {
  const missing = missingComponents(d);
  if (d.mod("hmm").state != null && d.mod("hmm").probabilities == null) missing.push("mô hình HMM đầy đủ, đang thay bằng MA20, MA50 và lợi suất 20 phiên");
  if (!s(obj(d.deep.sector).name)) missing.push("dữ liệu ngành");
  missing.push("định giá, kết quả kinh doanh và tin tức");
  return {
    id: "commentary",
    title: "Nhận định",
    result: d.action?.text ?? "Chưa có",
    tone: d.action?.tone,
    reading: `${view.good.length} điểm hỗ trợ, ${view.bad.length} rủi ro`,
    blocks: [
      what("Xâu chuỗi kết quả của các module bằng luật cố định, không dùng mô hình ngôn ngữ."),
      {
        kind: "columns",
        columns: [
          [{ kind: "bullets", title: "Điểm hỗ trợ", tone: "positive", items: view.good.length ? view.good : ["Không có chỉ số nào ủng hộ rõ rệt."] }],
          [{ kind: "bullets", title: "Rủi ro chính", tone: "negative", items: view.bad.length ? view.bad : ["Các chỉ số không nêu rủi ro nổi bật; rủi ro thị trường chung vẫn còn."] }],
        ],
      },
      ...(view.watch.length ? [{ kind: "bullets", title: "Điều cần theo dõi", items: view.watch } as Block] : []),
      { kind: "bullets", title: "Phần còn thiếu", items: missing.map((x) => `${capitalize(x)}.`) },
    ],
  };
}

export function buildModules(d: Data, sessions: number | null, end: unknown, view: Reading, change: Block[]): Module[] {
  const factors = scoringFactors(d);
  const drafts = [
    statistics(d), distribution(d), arima(d, sessions), garch(d), hmm(d), technical(d), directionalAlpha(d), context(d),
    agreement(d), monteCarlo(d), costs(d), tradePlan(d), liquidity(d), dataQuality(d, sessions, end), decision(d, change), commentary(d, view),
  ];
  return drafts.map((draft, i) => ({ ...draft, blocks: draft.result === ABSENT ? draft.blocks : [...draft.blocks, ...insight(draft.id, d, factors)], no: String(i + 1).padStart(2, "0") }));
}
