import { bins, cell, list, n, obj, plus, rows, s, type Data } from "./read";
import { fan, gauges, matrix, pctBars, signedBars } from "./charts";
import { DASH, day, isNum, num, pct, signedPct, vnd, vndShort } from "./format";
import { FACTORS, REGIMES, STATES } from "./labels";
import { surface } from "./surface";
import type { Block, Cell, Tone } from "./types";

/*
 * The second half of each module: figures derived from the published results by a stated
 * formula, then the reasoning that links the module to the conclusion. Nothing here is a
 * new forecast; a figure without its inputs is left out.
 */

type Factor = { id: string; value: number; weight: number; got: number; known: boolean };
type Point = [label: string, text: string] | false | null;

const chart = (title: string, c: ReturnType<typeof surface>, note?: string): Block => ({ kind: "chart", title, chart: c, note });
const explain = (...items: Point[]): Block[] => {
  const kept = items.filter((x): x is [string, string] => !!x && x[1] !== "");
  kept.sort((a, b) => ORDER.indexOf(a[0]) - ORDER.indexOf(b[0]));
  return kept.length ? [{ kind: "explain", items: kept }] : [];
};
const WHY = "Vì sao", MEANS = "Hiểu thế nào", IMPACT = "Ảnh hưởng tới điểm", LIMIT = "Giới hạn";
const ORDER = [WHY, MEANS, IMPACT, LIMIT];

/** Market multipliers of the validated scoring policy. */
const MULTIPLIERS: [string, number][] = [["BULL", 1.08], ["NEUTRAL", 1], ["WEAK", 0.92], ["BEAR", 0.85], ["CRISIS", 0.7]];
const range = (from: number, to: number, count: number) => Array.from({ length: count }, (_, i) => from + ((to - from) * i) / (count - 1));

/** Standard normal distribution function (Abramowitz–Stegun 7.1.26). */
export function normalCdf(z: number): number {
  const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x);
  const erf = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return z < 0 ? (1 - erf) / 2 : (1 + erf) / 2;
}

/** Share of a histogram at or below a level, linear inside a bin. */
export function shareBelow(all: { lower: number; upper: number; probability: number }[], level: number): number {
  return all.reduce((t, b) => t + b.probability * Math.min(Math.max((level - b.lower) / (b.upper - b.lower || 1), 0), 1), 0);
}

export type Fall = { start: string; low: string; depth: number; sessions: number; recovered: boolean };
/** Separate falls from a peak, deepest first. */
export function falls(points: { date: string; value: number }[]): Fall[] {
  const out: Fall[] = [];
  let open: Fall | null = null;
  for (const p of points) {
    if (p.value < -1e-6) {
      if (!open) { open = { start: p.date, low: p.date, depth: p.value, sessions: 0, recovered: false }; out.push(open); }
      open.sessions += 1;
      if (p.value < open.depth) { open.depth = p.value; open.low = p.date; }
    } else if (open) { open.recovered = true; open = null; }
  }
  return out.sort((a, b) => a.depth - b.depth);
}

/** Stop and target alone: the share of winning trades that pays for the losing ones and the cost. */
export const breakEven = (stop: number, target: number, cost: number) => (stop + cost) / (stop + target);

function impact(factors: Factor[], ids: string[], extra = ""): Point {
  const got = factors.filter((f) => ids.includes(f.id));
  if (!got.length) return null;
  return [IMPACT, `${got.map((f) => `${FACTORS[f.id].label} được ${num(f.value, 0)}/100, trọng số ${pct(f.weight, 0)}, góp ${num(f.got, 1)} trên tối đa ${num(f.weight * 100, 0)} điểm${f.known ? "" : " (thiếu dữ liệu, tạm tính)"}`).join(". ")}.${extra ? ` ${extra}` : ""}`];
}

export function insight(id: string, d: Data, factors: Factor[]): Block[] {
  const sigma = n(d.mod("stats").std_daily), multiplier = n(d.final.regime_multiplier) ?? 1;
  switch (id) {
    case "statistics": {
      const m = d.mod("stats"), mean = n(m.mean_daily), vol = n(m.annualized_vol), sharpe = n(m.sharpe), low = n(m.max_drawdown);
      const points = rows(d.research.drawdown).flatMap((p) => (s(p.date) && isNum(p.value) ? [{ date: s(p.date), value: p.value }] : []));
      const top = falls(points).slice(0, 4), under = points.filter((p) => p.value <= -0.1).length;
      return [
        ...(top.length ? [{ kind: "table", columns: [{ label: "Đợt giảm sâu nhất từ đỉnh", width: 28 }, { label: "Chạm đáy", width: 20 }, { label: "Độ sâu", align: "right", width: 14 }, { label: "Kéo dài", align: "right", width: 16 }, { label: "Về lại đỉnh cũ", width: 22 }], rows: top.map((f): Cell[] => [`Từ ${day(f.start)}`, day(f.low), cell(signedPct(f.depth), "negative"), `${f.sessions} phiên`, f.recovered ? "Đã về" : cell("Chưa về", "negative")]) } as Block] : []),
        ...explain(
          mean != null && vol != null && sharpe != null && [WHY, `Lợi suất bình quân quy năm ${signedPct(mean * 252)}, trừ lãi suất phi rủi ro 4,5% còn ${signedPct(mean * 252 - 0.045)}. Chia cho biến động ${pct(vol)} ra Sharpe ${num(sharpe)}. ${sharpe < 0 ? "Phần lời quá khứ chưa bằng gửi tiền ít rủi ro." : sharpe < 1 ? "Có lời hơn lãi suất, nhưng còn mỏng so với mức dao động phải chịu." : "Phần lời quá khứ lớn so với mức dao động phải chịu."}`],
          low != null && low < 0 && [MEANS, `Giảm ${pct(-low)} từ đỉnh thì phải tăng ${pct(1 / (1 + low) - 1)} mới về lại đỉnh cũ.${points.length ? ` Cổ phiếu nằm dưới đỉnh từ 10% trở lên trong ${under}/${points.length} phiên.` : ""} Đây là mức chịu đựng cần có nếu giữ lâu.`],
          impact(factors, ["sharpe"], "Trọng số nhỏ vì kết quả quá khứ ít giúp xếp hạng cổ phiếu cho 10 phiên tới."),
        ),
      ];
    }
    case "distribution": {
      const m = d.mod("dist"), in2 = n(m.within_2sigma), in3 = n(m.within_3sigma), rejects = n(m.reject_count);
      return explain(
        sigma != null && in2 != null && in2 < 1 && [MEANS, `Một phiên vượt 2 độ lệch chuẩn là phiên đổi hơn ${pct(2 * sigma)}. Trong dữ liệu, trung bình cứ ${num(1 / (1 - in2), 0)} phiên gặp một lần; theo phân phối chuẩn là khoảng 22 phiên.${in3 != null ? ` Phiên vượt 3 độ lệch chuẩn (hơn ${pct(3 * sigma)}) chiếm ${pct(1 - in3)}, chuẩn là 0,3%.` : ""}`],
        rejects != null && [WHY, rejects === 0 ? "Độ lệch, độ nhọn và Jarque–Bera đều nằm trong vùng chấp nhận, nên công thức dựa trên độ lệch chuẩn mô tả khá đúng cổ phiếu này." : "Phiên cực mạnh hoặc lệch một chiều nhiều hơn mức chuẩn, nên công thức chỉ dựa vào độ lệch chuẩn mô tả chưa đúng rủi ro."],
        impact(factors, ["distribution_quality"], "Module này nói về hình dạng rủi ro, không nói giá sẽ lên hay xuống."),
      );
    }
    case "arima": {
      const m = d.mod("arima"), sd = n(m.sigma), next = n(m.next_return_forecast), path = Array.isArray(m.forecast_path) ? m.forecast_path.filter(isNum) : [];
      if (sd == null || !path.length) return [];
      const half = 1.96 * sd * Math.sqrt(path.length), last = path[path.length - 1];
      return [
        chart("Dự báo ARIMA đặt trong vùng nhiễu 95%", fan(path.map((mid, i) => ({ mid, half: 1.96 * sd * Math.sqrt(i + 1) })), `Dự báo cộng dồn ${signedPct(last, 2)}, vùng nhiễu cộng trừ ${pct(half)}`), "Đường cam là dự báo, vùng màu là 1,96 × sigma × căn số phiên, tính xấp xỉ."),
        ...explain(
          [WHY, `Dự báo cộng dồn ${path.length} phiên là ${signedPct(last, 2)}, trong khi nhiễu có thể đẩy giá ±${pct(half)}. ${Math.abs(last) < half ? "Dự báo nằm lọt trong vùng nhiễu, nên không phân biệt được với số 0." : "Dự báo vượt ra ngoài vùng nhiễu, hiếm gặp và cần kiểm tra lại dữ liệu."}`],
          next != null && next !== 0 && [MEANS, `Cho phiên kế tiếp, độ nhiễu lớn gấp khoảng ${num(sd / Math.abs(next), 0)} lần tín hiệu.${sd / Math.abs(next) >= 10 ? " Lợi suất quá khứ gần như không giúp đoán phiên mai." : ""}`],
          [IMPACT, "Không cộng điểm nào. Kết quả này là lý do báo cáo dùng mô phỏng rủi ro thay vì một đường giá dự báo."],
        ),
      ];
    }
    case "garch": {
      const m = d.mod("garch"), al = n(m.alpha), be = n(m.beta), now = n(m.conditional_vol_daily), pers = n(m.persistence);
      if (al == null || be == null || now == null || pers == null || pers >= 1 || sigma == null) return explain(impact(factors, ["vol_regime"]));
      const base = sigma * sigma, omega = base * (1 - pers);
      const after = (shock: number, k: number) => Math.sqrt(base + pers ** (k - 1) * (omega + al * shock * shock + be * now * now - base));
      const cap = n(d.sim.price_limit_pct) ?? 0.07, shock = cap;
      return [
        chart("Mặt 3D: biến động ngày sau một cú sốc giá", surface({ label: `Biến động ngày theo cú sốc ở phiên kế tiếp và số phiên sau đó, từ công thức GARCH`, xs: range(-cap, cap, 21), ys: range(1, 10, 10), z: after, xName: "Giá đổi ở phiên kế tiếp", yName: "Số phiên sau đó", xText: (v) => signedPct(v, 0), yText: (v) => num(v, 0), zText: (v) => pct(v, 2) }), "Tính từ công thức GARCH(1,1) với α, β và phương sai nền ở trên. Hai mép cao là phiên tăng hoặc giảm hết biên độ."),
        ...explain(
          [WHY, `Mỗi phiên, biến động mới lấy ${pct(al, 0)} từ cú sốc vừa xảy ra và giữ ${pct(be, 0)} từ mức cũ; phần còn lại kéo về mức nền ${pct(sigma, 2)} mỗi ngày.`],
          [MEANS, `Biến động hiện tại đã tính cả phiên hôm nay. Nếu phiên kế tiếp giá đổi hết biên độ ${pct(shock, 0)}, biến động phiên sau đó là ${pct(after(shock, 1), 2)} thay vì ${pct(after(0, 1), 2)} khi giá đứng yên. Sau 5 phiên còn ${pct(after(shock, 5), 2)}. ${pers >= 0.9 ? "Cú sốc kéo dài, nên rủi ro cao không hết ngay sau một phiên yên." : "Cú sốc tắt nhanh."}`],
          impact(factors, ["vol_regime"], "GARCH còn cấp độ rộng cho mô phỏng Monte Carlo ở module 10."),
          [LIMIT, "GARCH coi tăng mạnh và giảm mạnh như nhau, và không cho biết chiều giá."],
        ),
      ];
    }
    case "hmm": {
      const days = rows(d.research.regime).map((r) => s(r.state)).filter((x) => STATES[x]), keys = ["BULL", "SIDEWAY", "BEAR"];
      if (days.length < 30) return explain(impact(factors, ["hmm_regime"]));
      const counts = keys.map((from) => keys.map((to) => days.filter((x, i) => i > 0 && days[i - 1] === from && x === to).length));
      const shares = counts.map((line) => { const sum = line.reduce((a, b) => a + b, 0); return line.map((v) => (sum ? v / sum : null)); });
      const runs: { state: string; length: number }[] = [];
      for (const x of days) { const last = runs[runs.length - 1]; if (last?.state === x) last.length += 1; else runs.push({ state: x, length: 1 }); }
      const current = runs[runs.length - 1], past = runs.slice(0, -1).filter((r) => r.state === current.state), stay = shares[keys.indexOf(current.state)]?.[keys.indexOf(current.state)];
      const name = STATES[current.state].text.toLowerCase(), avg = past.length ? past.reduce((t, r) => t + r.length, 0) / past.length : null;
      return [
        chart("Từ trạng thái hôm nay (hàng) sang phiên sau (cột)", matrix(keys.map((k) => STATES[k].text), shares, "Tỷ lệ chuyển trạng thái giữa hai phiên liền nhau"), `Đếm trên ${days.length} phiên đã qua, không phải xác suất dự báo của mô hình HMM.`),
        ...explain(
          [WHY, current.state === "SIDEWAY" ? "Giá chưa thoả đủ ba điều kiện của pha tăng hay pha giảm: thứ tự giá, MA20, MA50 và lợi suất 20 phiên vượt 2%." : `Giá, MA20 và MA50 xếp cùng một chiều và lợi suất 20 phiên vượt 2% theo chiều đó.`],
          [MEANS, `Cổ phiếu đã ở ${name} ${current.length} phiên liên tiếp.${avg != null ? ` ${past.length} lần trước kéo dài trung bình ${num(avg, 1)} phiên.` : ""}${stay != null ? ` Trong quá khứ, ${pct(stay, 0)} số phiên ${name} vẫn giữ nguyên trạng thái ở phiên sau.` : ""}`],
          impact(factors, ["hmm_regime"], "Pha tăng được 85, đi ngang 50, pha giảm 15."),
        ),
      ];
    }
    case "technical": {
      const t = d.mod("trend"), er = n(t.efficiency_ratio_20), r2 = n(t.r_squared), cmf = n(d.mod("flow").cmf_20), sr = d.mod("sr"), sup = n(sr.support), res = n(sr.resistance);
      const g = [er != null && { label: "Hệ số hiệu quả", value: er, min: 0, max: 1 }, r2 != null && { label: "R² đường xu hướng", value: r2, min: 0, max: 1 }, cmf != null && { label: "Dòng tiền CMF", value: cmf, min: -1, max: 1 }].filter((x): x is { label: string; value: number; min: number; max: number } => !!x);
      return [
        ...(g.length ? [chart("Ba thước đo trên thang của chúng", gauges(g))] : []),
        ...explain(
          er != null && [WHY, `Hệ số hiệu quả ${num(er)} nghĩa là quãng đường giá đi trong 20 phiên chỉ có ${pct(er, 0)} thành dịch chuyển thật, phần còn lại là đi tới đi lui.${r2 != null ? ` R² ${num(r2)} cho biết đường thẳng giải thích được ${pct(r2, 0)} dao động.` : ""}`],
          t.direction != null && [MEANS, `${t.direction === "DOWN" ? "Hướng đi xuống" : t.direction === "UP" ? "Hướng đi lên" : "Giá đi ngang"}${cmf == null ? "" : Math.abs(cmf) < 0.05 ? ", dòng tiền cân bằng" : t.direction !== "UP" && t.direction !== "DOWN" ? `, dòng tiền nghiêng về bên ${cmf > 0 ? "mua" : "bán"}` : (cmf > 0) === (t.direction === "UP") ? ", dòng tiền cùng chiều nên xu hướng được khối lượng ủng hộ" : ", nhưng dòng tiền ngược chiều nên xu hướng chưa được khối lượng xác nhận"}.${d.close && sup && res ? ` Từ giá đóng cửa tới hỗ trợ là ${signedPct(sup / d.close - 1)}, tới kháng cự là ${signedPct(res / d.close - 1)}.${sigma && Math.max(res / d.close - 1, 1 - sup / d.close) < sigma ? " Cả hai gần hơn một phiên dao động thường gặp, nên dễ bị xuyên qua." : ""}` : ""}`],
          impact(factors, ["trend_quality", "cmf"]),
        ),
      ];
    }
    case "directional_alpha": {
      const a = d.mod("alpha"), rs10 = n(a.rs_10d), rs20 = n(a.rs_20d), index = n(d.index.ret_20d), beta = n(a.beta), mom = n(d.mod("momentum_alpha").proj_pct_10);
      const bars = [rs20 != null && index != null && { label: "Cổ phiếu 20 phiên", value: rs20 + index }, index != null && { label: "VN-Index 20 phiên", value: index }, rs20 != null && { label: "Chênh lệch 20 phiên", value: rs20, strong: true }, rs10 != null && { label: "Chênh lệch 10 phiên", value: rs10, strong: true }].filter((x): x is { label: string; value: number; strong?: boolean } => !!x);
      return [
        ...(bars.length > 1 ? [chart("Cổ phiếu so với VN-Index", signedBars(bars, "So với VN-Index"))] : []),
        ...explain(
          rs20 != null && index != null && [WHY, `VN-Index đổi ${signedPct(index)} sau 20 phiên, cổ phiếu đổi ${signedPct(rs20 + index)}.${beta != null ? ` Với beta ${num(beta)}, phần đi theo thị trường khoảng ${signedPct(beta * index)}; phần còn lại là chuyện riêng của cổ phiếu.` : ""}`],
          rs10 != null && rs20 != null && [MEANS, `${rs10 < 0 && rs20 < 0 ? "Yếu hơn thị trường ở cả 10 và 20 phiên" : rs10 > 0 && rs20 > 0 ? "Mạnh hơn thị trường ở cả 10 và 20 phiên" : rs10 > rs20 ? "Sức mạnh đang cải thiện ở 10 phiên gần đây" : "Sức mạnh đang giảm ở 10 phiên gần đây"}.${mom != null ? ` Riêng động lượng giá của chính cổ phiếu, không so với chỉ số, cho dự phóng ${signedPct(mom)} trong 10 phiên tới.` : ""}`],
          impact(factors, ["alpha_composite"]),
        ),
      ];
    }
    case "context": {
      const raw = factors.reduce((t, f) => t + f.got, 0), regime = s(d.index.regime);
      const bars = [["1 phiên", d.index.ret_1d], ["5 phiên", d.index.ret_5d], ["20 phiên", d.index.ret_20d]].flatMap(([label, value]) => (isNum(value) ? [{ label: `VN-Index ${label}`, value }] : []));
      return [
        ...(bars.length ? [chart("Lợi suất VN-Index", signedBars(bars, "Lợi suất VN-Index"))] : []),
        ...(d.validated && raw ? [{ kind: "table", columns: [{ label: "Nếu VN-Index ở trạng thái", width: 40 }, { label: "Hệ số", align: "right", width: 20 }, { label: "Điểm của mã", align: "right", width: 20 }, { label: "So với mốc 80", width: 20 }], rows: MULTIPLIERS.map(([k, v]): Cell[] => { const score = k === regime && d.score != null ? d.score : Math.floor(Math.min(raw * v, 100) * 10) / 10; return [k === regime ? cell(`${REGIMES[k].text} (hiện tại)`) : REGIMES[k].text, num(v), k === regime ? cell(num(score, 1)) : num(score, 1), score >= 80 ? "Đạt" : "Chưa đạt"]; }) } as Block] : []),
        ...explain(
          [WHY, "Phần lớn cổ phiếu khó đi ngược thị trường chung lâu, nên điểm bị nhân theo trạng thái VN-Index thay vì chỉ cộng thêm."],
          [MEANS, `${d.validated && raw ? `Bảng trên giữ nguyên mọi chỉ số của ${d.symbol} và chỉ đổi thị trường. ` : ""}Trạng thái Xu hướng giảm hoặc Biến động mạnh chặn hẳn tín hiệu tích cực, dù điểm cao.`],
        ),
      ];
    }
    case "agreement": {
      const a = d.agreement, gross = n(a.forecast_ret), net = n(a.net_forecast_ret), vol = n(d.sim.vol_daily) ?? sigma;
      if (gross == null) return [];
      const noise = vol == null ? null : vol * Math.sqrt(d.horizon);
      return [
        ...(net != null ? [chart("Từ dự báo tới phần còn lại sau phí", signedBars([{ label: "Dự báo trước phí", value: gross }, { label: "Chi phí một vòng", value: net - gross }, { label: "Còn lại sau phí", value: net, strong: true }], "Dự báo", 2))] : []),
        ...explain(
          [WHY, "Chỉ động lượng và hồi quy về trung bình được bỏ phiếu. ARIMA, GARCH và HMM không bỏ phiếu vì chúng đo cấu trúc hoặc rủi ro, không đo chiều giá."],
          noise != null && [MEANS, `Dự báo ${signedPct(gross)} so với mức dao động thường gặp ±${pct(noise)} của ${d.horizon} phiên, tức bằng ${pct(Math.abs(gross) / noise, 0)} độ nhiễu. ${Math.abs(gross) < noise ? "Con số này cho biết độ nghiêng, không phải mức giá sẽ tới." : "Dự báo lớn hơn độ nhiễu, nhưng chưa có kiểm định cho thấy nó đáng tin hơn."}`],
          impact(factors, ["forecast_ret", "forecast_conf"]),
        ),
      ];
    }
    case "simulation_risk": {
      const path = rows(d.research.cone).flatMap((r) => (isNum(r.session) && isNum(r.p05) && isNum(r.p50) && isNum(r.p95) ? [{ k: r.session, p05: r.p05, p50: r.p50, p95: r.p95 }] : []));
      const end = bins(d.research.terminal_distribution), loss = n(d.sim.lock_risk_prob_loss_gt_3pct), mid = n(d.sim.return_p50);
      const last = path[path.length - 1];
      // A bell curve per session with its own width on each side, through the simulated P05, P50 and P95.
      const density = (x: number, k: number) => { const r = path[Math.round(k) - path[0].k], l = (r.p50 - r.p05) / 1.645, u = (r.p95 - r.p50) / 1.645, w = x < r.p50 ? l : u; return (Math.exp(-0.5 * ((x - r.p50) / (w || 1e-6)) ** 2) * 2) / ((l + u) * Math.sqrt(2 * Math.PI) || 1); };
      const below = (v: number) => (d.close == null ? DASH : `dưới ${vnd(d.close * (1 + v))} đồng`);
      const table = end.length > 1 ? [-0.05, -0.07, -0.1].map((v): Cell[] => [`Giảm hơn ${pct(-v, 0)}`, cell(`khoảng ${pct(shareBelow(end, v), 0)}`, "negative"), below(v)]) : [];
      return [
        ...(path.length > 2 ? [chart("Mặt 3D: phân phối lợi suất mô phỏng theo từng phiên", surface({ label: "Mật độ lợi suất mô phỏng theo mức lợi suất và số phiên", xs: range(last.p05 * 1.3, last.p95 * 1.3, 33), ys: path.map((r) => r.k), z: density, xName: "Lợi suất tích luỹ", yName: "Phiên thứ", xText: (v) => signedPct(v, 0), yText: (v) => num(v, 0), zText: (v) => `${num(v, 0)}%` }), "Đỉnh cao và hẹp ở phiên đầu, thấp và rộng dần về sau: càng xa càng khó đoán. Thang màu là mật độ, % kịch bản trên mỗi 1% lợi suất. Đường cong dựng xấp xỉ qua phân vị 5%, 50%, 95% của mô phỏng, trước khi giãn dải.")] : []),
        ...(table.length ? [{ kind: "table", columns: [{ label: `Mức giảm sau ${d.horizon} phiên`, width: 30 }, { label: "Tỷ lệ kịch bản", align: "right", width: 24 }, { label: "Tức giá còn", width: 46 }], rows: [...(loss == null ? [] : [["Giảm hơn 3%", cell(pct(loss), "negative"), below(-0.03)] as Cell[]]), ...table] } as Block] : []),
        ...explain(
          [WHY, `Mỗi kịch bản bốc lại các phiên đã xảy ra, chỉnh theo biến động hiện tại và chặn ở biên độ ngày. ${mid != null && Math.abs(mid) < 0.01 ? "Trung vị gần 0, nên hai phía tăng và giảm khá cân; điều mô phỏng cho biết là độ rộng." : mid != null ? `Trung vị ${signedPct(mid)} mang theo đà của quá khứ, không phải dự báo chiều giá; điều mô phỏng cho biết là độ rộng.` : ""}`],
          path.length > 2 && [MEANS, `Dải mô phỏng rộng ${num((path[0].p95 - path[0].p05) * 100, 1)} điểm phần trăm sau phiên đầu và ${num((last.p95 - last.p05) * 100, 1)} điểm sau ${last.k} phiên. Rủi ro tăng theo thời gian nắm giữ.`],
          impact(factors, ["lock_safety"], "Đây là nhân tố nặng nhất: 0% kịch bản giảm hơn 3% được 100 điểm, từ 50% trở lên được 0."),
        ),
      ];
    }
    case "costs": {
      const c = d.cost, com = n(c.commission_bps_per_side), tax = n(c.sell_tax_bps), slip = n(c.slippage_bps_per_side), total = n(c.roundtrip_bps);
      if (com == null || tax == null || slip == null || total == null) return [];
      const parts = [{ label: "Phí mua và bán", value: (com * 2) / 1e4 }, { label: "Thuế bán", value: tax / 1e4 }, { label: "Trượt giá", value: (slip * 2) / 1e4 }, { label: "Tổng một vòng", value: total / 1e4, strong: true }];
      return [
        chart("Chi phí một vòng mua bán gồm những gì", pctBars(parts, "Chi phí một vòng", 2)),
        ...explain(
          [MEANS, `Giá phải tăng hơn ${pct(total / 1e4, 2)} mới bắt đầu có lời.${sigma != null ? ` Con số này bằng ${pct(total / 1e4 / sigma, 0)} mức dao động thường gặp của một phiên.` : ""} Chi phí nhỏ mỗi lần nhưng cộng dồn: mua bán 12 vòng một năm tốn khoảng ${pct((total / 1e4) * 12)} vốn quay vòng, trước khi tính lãi lỗ.`],
          [IMPACT, "Không có trọng số riêng. Chi phí được trừ vào dự báo ở module 09 và vào kế hoạch ở module 12."],
        ),
      ];
    }
    case "trade_plan": {
      const p = d.plan, stop = n(p.stop_atr_multiple), target = n(p.target_atr_multiple), cost = n(p.cost_atr);
      if (!d.planValid || stop == null || target == null || cost == null) return explain([IMPACT, "Không có điểm riêng, nhưng thiếu kế hoạch hợp lệ thì mô hình không thể ra tín hiệu tích cực."]);
      const need = breakEven(stop, target, cost), atr = n(p.atr14);
      return [
        chart("Mặt 3D: tỷ lệ lệnh thắng cần có để hoà vốn", surface({ label: "Tỷ lệ lệnh thắng cần để hoà vốn theo khoảng cách dừng lỗ và mục tiêu", xs: range(1, 3, 13), ys: range(1.5, 4, 13), z: (a, b) => breakEven(a, b, cost), xName: "Dừng lỗ (lần ATR)", yName: "Mục tiêu (lần ATR)", xText: (v) => num(v, 1), yText: (v) => num(v, 1), zText: (v) => pct(v, 0), mark: { x: stop, y: target, text: `Kế hoạch ${pct(need, 0)}` } }), "Phép tính (dừng lỗ + chi phí) ÷ (dừng lỗ + mục tiêu), chỉ xét hai kết cục. Đây là mức cần có, không phải dự báo tỷ lệ thắng."),
        ...explain(
          [WHY, `Dừng lỗ ${num(stop, 1)} ATR và mục tiêu ${num(target, 1)} ATR được chọn từ 25 cặp đã thử trên cùng bộ kịch bản mô phỏng.${atr != null && d.close ? ` Một ATR là ${pct(atr / d.close)} giá, tức biên độ thường gặp của một phiên.` : ""}`],
          [MEANS, `Với cặp này, cần khoảng ${num(need * 100, 0)} lệnh thắng trong 100 lệnh mới hoà vốn sau phí. ${stop <= 1 ? "Dừng lỗ chỉ bằng một phiên dao động, nên dễ bị chạm dù xu hướng chưa đổi." : "Dừng lỗ rộng hơn một phiên dao động, nên mỗi lần sai mất nhiều hơn."}`],
          [LIMIT, "Báo cáo không biết tỷ lệ thắng thật của kế hoạch: kiểm định mới đo trước phí."],
        ),
      ];
    }
    case "liquidity": {
      const adv = n(d.liquidity.adv20_vnd);
      if (!adv) return [];
      const need = (v: number) => Math.ceil(v / (adv * 0.05));
      return [
        { kind: "table", columns: [{ label: "Giá trị muốn bán", width: 34 }, { label: "Tỷ trọng một phiên", align: "right", width: 28 }, { label: "Số phiên để bán hết", align: "right", width: 38 }], rows: [1e8, 1e9, 1e10, 5e10].map((v): Cell[] => [`${vndShort(v)} đồng`, pct(v / adv, v / adv < 0.01 ? 2 : 1), cell(`${num(need(v), 0)} phiên`, need(v) > 5 ? "negative" : undefined)]) },
        ...explain(
          [MEANS, "Bảng giả định mỗi phiên chỉ bán tối đa 5% giá trị giao dịch để không tự đẩy giá xuống. Thị trường xấu thì thanh khoản thường giảm và thời gian thoát dài hơn."],
          impact(factors, ["liquidity"], "Điểm cao nói rằng dễ mua bán, không nói rằng nên mua."),
        ),
      ];
    }
    case "data_quality": {
      const all = Object.values(obj(d.deep.modules)).map(obj), ok = all.filter((m) => m.available !== false).length, stand = d.mod("hmm").state != null && d.mod("hmm").probabilities == null;
      return explain(
        all.length > 0 && [MEANS, `${stand ? ok - 1 : ok}/${all.length} mô hình thành phần chạy đầy đủ${stand ? "; HMM dùng quy tắc MA20, MA50 thay thế" : ""}. ${ok < all.length ? "Phần thiếu được ghi rõ ở từng module và làm giảm giá trị của kết luận." : ""}`],
        impact(factors, ["data_quality"], "Dữ liệu tốt là điều kiện để đọc báo cáo, không phải lý do để mua."),
      );
    }
    case "decision": {
      const by = (id: string) => factors.find((f) => f.id === id), risk = by("lock_safety"), trend = by("trend_quality"), raw = factors.reduce((t, f) => t + f.got, 0), loss = n(d.sim.lock_risk_prob_loss_gt_3pct);
      if (!risk || !trend) return [];
      const rest = raw - risk.got - trend.got, final = (l: number, q: number) => Math.min((rest + Math.max(0, 1 - l / 0.5) * 100 * risk.weight + q * trend.weight) * multiplier, 100);
      const gain = [...factors].filter((f) => f.id !== "data_quality" && f.value < 99.5).map((f) => ({ f, score: Math.min((raw + (100 - f.value) * f.weight) * multiplier, 100) })).sort((a, b) => b.score - a.score).slice(0, 5);
      const reach = gain.find((g) => g.score >= 80);
      return [
        ...(d.validated && loss != null && loss <= 0.5 ? [chart("Mặt 3D: điểm cuối khi hai nhân tố nặng nhất thay đổi", surface({ label: "Điểm cuối theo tỷ lệ kịch bản giảm hơn 3% và điểm chất lượng xu hướng", xs: range(0, 0.5, 11), ys: range(0, 100, 11), z: final, xName: "Kịch bản giảm hơn 3%", yName: "Chất lượng xu hướng", xText: (v) => pct(v, 0), yText: (v) => num(v, 0), zText: (v) => num(v, 0), mark: { x: loss, y: trend.value, text: `Hiện tại ${num(d.score, 1)}` } }), "Tính bằng đúng công thức chấm điểm, giữ nguyên các nhân tố còn lại và trạng thái VN-Index.")] : []),
        ...(gain.length ? [{ kind: "table", columns: [{ label: "Nếu riêng nhân tố này đạt tối đa", width: 46 }, { label: "Điểm hiện tại", align: "right", width: 27 }, { label: "Điểm cuối sẽ là", align: "right", width: 27 }], rows: gain.map(({ f, score }): Cell[] => [FACTORS[f.id].label, `${num(f.value, 0)}/100`, cell(num(Math.floor(score * 10) / 10, 1), score >= 80 ? "positive" : undefined)]) } as Block] : []),
        ...((d.score ?? 0) < 80 && gain.length ? explain([MEANS, reach ? `Riêng ${FACTORS[reach.f.id].label.toLowerCase()} đạt tối đa đã đủ đưa điểm qua 80.` : "Không nhân tố nào tự mình đưa điểm qua 80. Cần nhiều nhân tố cùng cải thiện, nên một phiên tăng mạnh khó làm đổi kết luận."]) : []),
      ];
    }
    case "commentary": {
      type Row = { q: string; a: string; tone: Tone };
      const t = d.mod("trend"), rs = n(d.mod("alpha").rs_20d), cmf = n(d.mod("flow").cmf_20), net = n(d.agreement.net_forecast_ret), loss = n(d.sim.lock_risk_prob_loss_gt_3pct), state = STATES[s(d.mod("hmm").state)], regime = REGIMES[s(d.index.regime)], liquid = d.liquidity.meets_min_adv20;
      const all = [
        state && { q: "05 Cổ phiếu đang ở pha nào?", a: state.text, tone: state.tone },
        t.direction != null && { q: "06 Xu hướng 20 phiên?", a: t.direction === "UP" ? "Đi lên" : t.direction === "DOWN" ? "Đi xuống" : "Đi ngang", tone: t.direction === "UP" ? "positive" : t.direction === "DOWN" ? "negative" : "neutral" },
        cmf != null && { q: "06 Dòng tiền nghiêng về đâu?", a: `CMF ${num(cmf)}`, tone: Math.abs(cmf) < 0.05 ? "neutral" : cmf > 0 ? "positive" : "negative" },
        rs != null && { q: "07 Có mạnh hơn VN-Index?", a: signedPct(rs), tone: plus(rs) ?? "neutral" },
        regime && { q: "08 Thị trường chung ra sao?", a: regime.text, tone: regime.tone },
        net != null && { q: "09 Dự báo sau phí còn dương?", a: signedPct(net), tone: plus(net) ?? "neutral" },
        loss != null && { q: "10 Rủi ro giảm hơn 3%?", a: pct(loss), tone: loss >= 0.33 ? "negative" : loss >= 0.2 ? "neutral" : "positive" },
        typeof liquid === "boolean" && { q: "13 Có dễ mua bán?", a: liquid ? "Đạt ngưỡng" : "Chưa đạt", tone: liquid ? "positive" : "negative" },
      ].filter((x) => !!x) as Row[];
      const count = (tone: Tone) => all.filter((x) => x.tone === tone).length, up = count("positive"), down = count("negative");
      const against = all.filter((x) => x.tone === "negative").map((x) => x.q.slice(0, 2)), pro = all.filter((x) => x.tone === "positive").map((x) => x.q.slice(0, 2));
      return all.length < 3 ? [] : [
        { kind: "table", columns: [{ label: "Đối chiếu các module", width: 46 }, { label: "Trả lời", width: 27 }, { label: "Nghiêng về", width: 27 }], rows: all.map((x): Cell[] => [x.q, cell(x.a, x.tone), x.tone === "positive" ? "Ủng hộ" : x.tone === "negative" ? "Bất lợi" : "Trung tính"]) },
        ...explain(
          [MEANS, `${up}/${all.length} câu trả lời ủng hộ, ${down} bất lợi, ${all.length - up - down} trung tính. ${up && down ? `Phần ủng hộ đến từ module ${list([...new Set(pro)])}; phần bất lợi đến từ module ${list([...new Set(against)])}.` : up ? "Không có câu trả lời bất lợi." : down ? "Không có câu trả lời ủng hộ." : ""}`],
          [WHY, `Các câu này không ngang nhau: điểm cuối ${d.score == null ? DASH : num(d.score, 1)} đã tính theo trọng số, trong đó rủi ro giảm giá nặng nhất.${d.action ? ` Cùng các điều kiện ở module 15, mô hình xếp vào “${d.action.text}”.` : ""}`],
        ),
      ];
    }
    default:
      return [];
  }
}
