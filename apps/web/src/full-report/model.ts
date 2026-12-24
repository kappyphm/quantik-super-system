import { CRITERIA } from "@/app/screener/evidence";
import { NOT_PROVEN, buildFirstScreen } from "@/design-quant/lib/quant-first-screen";
import type { AnalysisReport } from "@/lib/api";
import { DICTIONARY } from "@/lib/dictionary";
import { radar, scoreScale } from "./charts";
import { DASH, dateTime, day, isNum, num, pct, signedPct, vnd } from "./format";
import { RANK_BANDS, REGIMES, TYPICAL_LOSS_PROB } from "./labels";
import { buildModules, scoringFactors, type Module, type Reading } from "./modules";
import { cell, list, n, obj, read, reasonText, s, type Data } from "./read";
import type { Block, Cell, FullReport, Section } from "./types";

/*
 * Turns one analysis payload into the full report: an overview with the radar, the
 * sixteen modules, then two appendices. Every figure is read from the payload; the
 * wording follows fixed rules, so the same payload gives the same report on screen and
 * in the PDF.
 */

/** Axis order puts factors of one kind next to each other: performance, state, risk, forecast, data. */
const RADAR_AXES: [id: string, label: string][] = [
  ["sharpe", "Sharpe"],
  ["alpha_composite", "Alpha"],
  ["cmf", "Dòng tiền"],
  ["trend_quality", "Xu hướng"],
  ["hmm_regime", "Trạng thái"],
  ["vol_regime", "Biến động"],
  ["distribution_quality", "Phân phối"],
  ["lock_safety", "Rủi ro giảm"],
  ["forecast_ret", "Dự báo"],
  ["forecast_conf", "Tin cậy"],
  ["liquidity", "Thanh khoản"],
  ["data_quality", "Dữ liệu"],
];

/** Rules that turn the figures into supporting points, risks and things to watch. */
function observe(d: Data, sessions: number | null): Reading {
  const trend = d.mod("trend"), alpha = d.mod("alpha"), flow = d.mod("flow"), stats = d.mod("stats");
  const vol = d.mod("vol"), hmm = d.mod("hmm"), sr = d.mod("sr");
  const loss = n(d.sim.lock_risk_prob_loss_gt_3pct), net = n(d.agreement.net_forecast_ret), rs20 = n(alpha.rs_20d);
  const cmf = n(flow.cmf_20), er = n(trend.efficiency_ratio_20), sharpe = n(stats.sharpe), dd = n(stats.max_drawdown);
  const volRatio = n(vol.vol_ratio), regime = s(d.index.regime), up = trend.direction === "UP";
  const var95 = n(obj(d.research.risk_metrics).var_95), stretch = n(d.mod("mean_reversion").z_vs_ma20_atr);
  // The validation sample only holds liquid stocks with a year of history.
  const comparable = d.validated && d.liquidity.meets_min_adv20 === true && (sessions ?? 0) >= 252;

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
    const mean = comparable ? `, ${gap < 0 ? "thấp hơn" : gap > 0 ? "cao hơn" : "bằng"} mức bình quân ${pct(TYPICAL_LOSS_PROB, 0)} của mẫu kiểm định` : "";
    add(true, `${pct(loss)} kịch bản mô phỏng có giá giảm hơn 3% sau ${d.horizon} phiên${mean}.`, comparable && gap < 0 ? good : bad);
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
  add(d.plan.valid === false, "Không có kế hoạch giá đạt điều kiện.", bad);
  if (var95 != null) add(var95 < 0, `5% kịch bản xấu nhất giảm từ ${pct(Math.abs(var95))} trở lên sau ${d.horizon} phiên.`, bad);
  if (stretch != null) add(stretch > 1.5, `Giá đã đi xa trung bình 20 phiên, cao hơn ${num(stretch, 1)} lần ATR.`, bad);
  add(d.agreement.signal_strong === false && (net ?? 0) > 0, "Các mô hình dự báo chưa đồng thuận đủ mạnh ở chiều tăng.", bad);

  const watch: string[] = [];
  if (d.score != null && d.score < 80) watch.push(`Điểm cần thêm ${num(80 - d.score, 1)} để chạm mốc 80 của nhóm Rất tích cực.`);
  if (d.planValid) watch.push(`Giá xuống ${vnd(d.plan.stop_loss)} đồng là chạm mức dừng lỗ của kế hoạch.`);
  if (isNum(sr.resistance)) watch.push(`Kháng cự gần nhất ở ${vnd(sr.resistance)} đồng${isNum(sr.support) ? `, hỗ trợ gần nhất ở ${vnd(sr.support)} đồng` : ""}.`);
  else if (isNum(sr.support)) watch.push(`Hỗ trợ gần nhất ở ${vnd(sr.support)} đồng; giá đang trên mọi đỉnh gần đây.`);
  if (regime && regime !== "UNKNOWN" && regime !== "BEAR" && regime !== "CRISIS") watch.push("VN-Index chuyển sang xu hướng giảm sẽ kéo điểm xuống và chặn tín hiệu tích cực.");
  return { good, bad, watch };
}

function overview(d: Data, modules: Module[], risks: string[]): Section {
  const reasons = d.reasonCodes.map(reasonText).filter((r): r is string => !!r);
  const band = isNum(d.sim.return_p05) && isNum(d.sim.return_p95);
  const garch = d.mod("garch"), stats = d.mod("stats"), loss = n(d.sim.lock_risk_prob_loss_gt_3pct);
  const lead = [
    d.action ? `Mô hình xếp ${d.symbol} vào trạng thái “${d.action.text}”${reasons.length ? ` vì ${list([...new Set(reasons)])}` : ""}. ${NOT_PROVEN}` : "",
    band ? `Dải dự báo 90% cho ${d.horizon} phiên tới đi từ ${signedPct(d.sim.return_p05)} đến ${signedPct(d.sim.return_p95)}.` : "",
  ].filter(Boolean).join(" ");
  const factors = scoringFactors(d);
  const axes = RADAR_AXES.flatMap(([id, label]) => {
    const f = factors.find((x) => x.id === id);
    return f ? [{ label, name: f.label, value: f.known ? f.value : null }] : [];
  });
  const open = axes.filter((a) => a.value == null).map((a) => a.name.toLowerCase());
  return {
    id: "overview",
    title: "Tổng quan",
    blocks: [
      ...(lead ? [{ kind: "lead", text: lead } as Block] : []),
      {
        kind: "kpis",
        items: [
          { label: "Điểm định lượng", value: d.score == null ? DASH : `${num(d.score, 1)}/100`, note: d.rank ? `Xếp hạng ${d.rank.text}` : undefined, tone: d.rank?.tone },
          { label: "Trạng thái mô hình", value: d.action?.text ?? DASH, tone: d.action?.tone },
          { label: "Giá đóng cửa", value: d.close == null ? DASH : `${vnd(d.close)} đ`, note: `Phiên ${day(d.session)}` },
          { label: `Dải 90% sau ${d.horizon} phiên`, value: band ? `${signedPct(d.sim.return_p05)} / ${signedPct(d.sim.return_p95)}` : DASH, note: isNum(d.sim.return_p50) ? `Trung vị ${signedPct(d.sim.return_p50)}` : undefined },
          { label: "Kịch bản giảm hơn 3%", value: pct(loss), note: `Sau ${d.horizon} phiên, chưa tính phí` },
          { label: "Biến động năm", value: pct(garch.conditional_vol_annualized ?? stats.annualized_vol, 0), note: isNum(garch.conditional_vol_annualized) ? "Mức hiện tại theo GARCH" : "Tính trên cả cửa sổ" },
        ],
      },
      ...(d.score == null ? [] : [{ kind: "chart", title: "Vị trí trên thang điểm", chart: scoreScale(d.score, RANK_BANDS) } as Block]),
      ...(axes.length > 2
        ? [{
            kind: "chart",
            title: "Radar 12 nhân tố chấm điểm (0–100)",
            chart: radar(axes),
            legend: [{ c: "primary", text: "Điểm của từng nhân tố" }, { c: "neutral", text: "Vòng 50: nửa thang điểm" }],
            note: `Càng ra ngoài càng thuận lợi; với Rủi ro giảm, ra ngoài là rủi ro thấp.${open.length ? ` Để trống vì thiếu dữ liệu: ${list(open)}.` : ""}`,
          } as Block]
        : []),
      ...(risks.length ? [{ kind: "bullets", title: "Rủi ro cần xem trước", tone: "negative", items: risks } as Block] : []),
      { kind: "heading", text: "Kết quả của 16 module" },
      {
        kind: "table",
        columns: [{ label: "Module", width: 25 }, { label: "Kết quả", width: 25 }, { label: "Cách đọc", width: 50 }],
        rows: modules.map((m): Cell[] => [`${m.no} ${m.title}`, cell(m.result, m.tone), m.reading]),
      },
    ],
  };
}

function signalsAppendix(report: AnalysisReport): Section | null {
  const groups = obj(obj(report.scoring).groups);
  const parts = ([["strong", "Sức mạnh"], ["accumulation", "Tích luỹ"], ["distribution", "Phân phối"]] as const).flatMap(([id, title]) => {
    const items = Object.entries(obj(obj(groups[id]).criteria)).filter(([code]) => CRITERIA[code]);
    return items.length ? [{ id, title, items, hit: items.filter(([, v]) => obj(v).state === "TRUE").length }] : [];
  });
  if (!parts.length) return null;
  const line = parts.map((g) => `${g.hit}/${g.items.length} dấu hiệu ${g.title.toLowerCase()}`);
  return {
    id: "signals",
    title: "Phụ lục: 21 dấu hiệu giá và khối lượng",
    blocks: [
      { kind: "text", text: `Phiên này có ${list(line)}.${parts.some((g) => g.id === "distribution") ? " Dấu hiệu phân phối cho thấy bên bán đang chiếm ưu thế, nên càng ít càng tốt." : ""} Các dấu hiệu này mô tả giá và khối lượng, không cộng vào điểm định lượng.` },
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

function methodAppendix(d: Data): Section {
  return {
    id: "method",
    title: "Phụ lục: kiểm định và giới hạn",
    blocks: [
      ...(d.validated
        ? [
            { kind: "text", text: "Mô hình được chạy lùi trên 711 mã HOSE và HNX, 190 mốc từ 03/2019 đến 11/2026, tổng 28.894 lần chấm điểm. Mẫu chỉ gồm mã giao dịch từ 5 tỷ đồng mỗi phiên và có ít nhất 252 phiên lịch sử; mã UPCOM chưa được kiểm định." } as Block,
            {
              kind: "table",
              columns: [{ label: "Phép đo", width: 45 }, { label: "Kết quả", align: "right", width: 12 }, { label: "Ý nghĩa", width: 43 }],
              rows: [
                ["Rank IC giữa điểm và lợi suất 10 phiên sau, 2023–2026", cell("0,029"), "Liên hệ yếu (t = 1,8); cả giai đoạn từ 2019 là 0,047 (t = 3,0)"],
                ["Dải 90% chứa kết quả thật, 2023–2026", cell("94%"), "Dải hơi rộng so với thực tế. Cả giai đoạn từ 2019 là 92,6%, gồm cả những năm dùng để chỉnh dải"],
                ["Nhóm Tín hiệu tích cực so với thị trường", cell("Chưa đủ"), "Chưa đủ bằng chứng nhóm này tốt hơn thị trường sau phí"],
                ["Kế hoạch giá sau phí", cell("Chưa kiểm"), "Mới đo trước phí; chưa biết kế hoạch còn lãi sau phí hay không"],
                ["Đoán chiều giá", cell("Không đạt"), "Xác suất tăng của mô phỏng không hơn mức nền"],
              ],
            } as Block,
          ]
        : [{ kind: "text", text: "Báo cáo theo phiên bản mô hình khác với phiên bản đã kiểm định, nên không nêu kết quả kiểm định." } as Block]),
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
  // Same rules as the first screen, so the conclusion never differs between the two.
  const first = buildFirstScreen(report, new Date(report.generated_at || createdAt || Date.now()));
  const change: Block[] = first.change
    ? [{ kind: "bullets", title: first.change.title, items: first.change.text ? [first.change.text] : first.change.items.map((x) => `${x.met ? "Đạt" : "Chưa đạt"}: ${x.text}.${x.note ? ` ${x.note}` : ""}`) }]
    : [];
  const modules = buildModules(d, sessions, d.research.end ?? report.last_session, observe(d, sessions), change);
  const risks = first.risks.map((r) => (r.value ? `${r.value}: ${r.text}.` : `${r.text}.`));
  const sections: (Section | null)[] = [overview(d, modules, risks), ...modules, signalsAppendix(report), methodAppendix(d)];
  return {
    symbol: d.symbol,
    session: day(d.session),
    createdAt: dateTime(report.generated_at || createdAt),
    headline: d.score == null ? "Báo cáo định lượng" : `Điểm ${num(d.score, 1)}/100${d.rank ? `, xếp hạng ${d.rank.text}` : ""}`,
    fileName: `QuanTik-${d.symbol}-${d.session || "bao-cao"}.pdf`,
    sections: sections.filter((x): x is Section => x !== null),
    disclaimer: DICTIONARY.canh_bao_mo_hinh.vi,
  };
}
