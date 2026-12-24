"use client";
import type { AnalysisReport } from "@/design-quant/lib/api/analysis";
import { stamp } from "@/design-quant/lib/api/contracts";
import { metricText, number, record } from "@/design-quant/lib/quant-reader";
import TermHint from "./term-hint";
import { readableMetrics } from "@/design-quant/lib/quant-presentation";

// Read published values only: do not derive a new decision, forecast or position size.
function metrics(report: AnalysisReport, section: string) {
  return readableMetrics(report.sections[section]);
}
function output(value: unknown) {
  const result = record(value);
  return result.error || result.available === false || result.disabled === true ? {} : result;
}
const numeric = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? value : undefined;
const price = (value: unknown) => numeric(value) != null && Number(value) > 0 ? number(value) : "—";
const percentage = (value: unknown) => number(value, "%");
const card = "min-w-0 rounded border border-[var(--border)] bg-[var(--surface)] px-4 sm:px-6";
const grid = "grid min-w-0 grid-cols-2 gap-x-4 gap-y-6 lg:grid-cols-4";

function Metric({ label, value, id, term }: { label: string; value: string; id: string; term: string }) {
  return <div className="min-w-0" data-action-metric={id}><dt className="text-[13px] leading-5 text-[var(--muted)]"><TermHint id={term}>{label}</TermHint></dt><dd className={`mt-2 break-words font-mono text-xl leading-8 ${id === "sl" ? "text-[var(--negative)]" : id === "tp1" || id === "tp2" ? "text-[var(--positive)]" : ""}`}>{value}</dd></div>;
}

/** Price plan and supporting figures, folded under the first screen of the report. */
export function QuantActionSummary({ report }: { report: AnalysisReport }) {
  const trade = metrics(report, "trade_plan"), sl = output(trade.sl), pos = output(trade.pos), account = output(trade.account);
  const forecast = output(metrics(report, "agreement").fcast), costs = output(metrics(report, "costs").costs);
  const simulation = output(metrics(report, "simulation_risk").simulation_risk), risk = output(simulation.lock_risk);
  const quality = output(metrics(report, "data_quality").data_quality), liquidity = output(metrics(report, "liquidity").liquidity);
  const horizon = numeric(forecast.horizon), sized = numeric(pos.shares) != null, planned = numeric(sl.sl_swing) != null;
  return <div className="grid min-w-0 gap-3">
    <details className={card}>
      <summary className="cursor-pointer py-4 text-base font-medium">Kế hoạch giá (có điều kiện)</summary>
      <div className="grid gap-5 border-t border-[var(--border)] py-5">
        {planned ? <>
          <dl aria-label="Giá vào, dừng lỗ và mục tiêu" className={grid}>
            {([["entry", "Giá vào (đóng cửa phiên)", "entry", sl.entry], ["sl", "Dừng lỗ", "stop_loss", sl.sl_swing], ["tp1", "Chốt lời 1", "take_profit", sl.tp1], ["tp2", "Chốt lời 2", "take_profit", sl.tp2]] as const).map(([id, label, term, value]) => <Metric key={id} id={id} label={label} term={term} value={price(value)}/>)}
          </dl>
          <p className="text-[13px] leading-6 text-[var(--muted)]">Đơn vị: đồng. Có thể không bán được trong 2 phiên đầu vì cổ phiếu chưa về.</p>
          {sized ? <>
            <dl className={grid}>
              <Metric id="shares" label="Số cổ phiếu" term="action_shares" value={number(pos.shares)}/>
              <Metric id="allocation" label="Tỷ trọng / vốn tham chiếu" term="action_allocation" value={percentage(pos.pct_acct)}/>
              <Metric id="risk-nav" label="Rủi ro / vốn tham chiếu" term="action_risk_nav" value={percentage(pos.risk_pct_nav)}/>
            </dl>
            <p className="text-[13px] leading-6 text-[var(--muted)]">Vốn tham chiếu {number(account.size)} đồng, không phải vốn của bạn.</p>
          </> : <p className="text-[13px] leading-6 text-[var(--muted)]">Mô hình chưa đủ điều kiện, nên báo cáo không nêu khối lượng. Các mức giá chỉ để tham khảo.</p>}
        </> : <p className="text-sm leading-7">Không có kế hoạch giá cho phiên này.</p>}
      </div>
    </details>
    <details className={card}>
      <summary className="cursor-pointer py-4 text-base font-medium">Dự báo, chi phí và chất lượng dữ liệu</summary>
      <div className="grid gap-5 border-t border-[var(--border)] py-5">
        <dl className={grid}>
          <Metric id="forecast" label="Dự báo trước chi phí" term="action_forecast" value={percentage(forecast.ensemble_ret_pct)}/>
          <Metric id="cost" label="Chi phí khứ hồi" term="action_cost" value={percentage(costs.roundtrip_cost_pct)}/>
          <Metric id="forecast-net" label="Dự báo sau chi phí" term="action_net" value={percentage(costs.net_forecast_pct)}/>
          <Metric id="horizon" label="Thời gian dự báo" term="action_horizon" value={horizon != null ? number(horizon, " phiên") : "—"}/>
          <Metric id="agreement" label="Đồng thuận mô hình" term="action_agreement" value={forecast.active_models === 1 ? "Chỉ 1 mô hình" : percentage(forecast.agreement_pct)}/>
          <Metric id="loss" label="Giá giảm hơn 3% cuối kỳ" term="action_lock_loss" value={percentage(risk.prob_loss_gt_3pct)}/>
          {planned ? <Metric id="rr-net" label="Lãi/lỗ sau chi phí" term="action_rr_net" value={number(sl.rr_net_cost, "x")}/> : null}
          <Metric id="lock-sessions" label="Cửa sổ khóa thanh toán" term="action_lock_sessions" value={number(risk.lock_sessions, " phiên")}/>
        </dl>
        <div className="flex flex-wrap gap-x-5 gap-y-2 text-[13px] leading-6 text-[var(--muted)]">
          <span><TermHint id="action_quality">Dữ liệu</TermHint>: {metricText(quality.status)} · {number(quality.score, "/100")}</span>
          <span><TermHint id="action_liquidity">Thanh khoản</TermHint>: {liquidity.pass === true ? "Đạt điều kiện" : liquidity.pass === false ? "Chưa đạt điều kiện" : "Chưa có kết quả"}</span>
          <span>Phân tích lúc {stamp(report.evaluated_at)}</span>
        </div>
      </div>
    </details>
  </div>;
}
