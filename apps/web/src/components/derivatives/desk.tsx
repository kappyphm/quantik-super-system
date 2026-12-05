"use client";
import { Activity, BarChart3, Layers, LineChart } from "lucide-react";
import { api } from "@/lib/api/client";
import { formatDate, formatNumber, formatPercent, formatPrice, formatVnd } from "@/lib/api/format";
import { bandFlags, cwValuation } from "@/content/engine-labels";
import type { FuturesBoard } from "@/lib/api/types";
import { Guard } from "../account/session";
import { ResourceState, useResource } from "../account/common";
import { PageHeading } from "../ui";
import { SmileChart, type SmilePoint } from "../charts/smile-chart";
import { Badge, Card, Collapsible, Meter, Metric, Metrics, StatCard, TableWrap, kit, type Tone } from "../kit/kit";
import styles from "../analysis/analysis.module.css";
import d from "./desk.module.css";

const valTone = (v: string | null | undefined): Tone => (v === "cheap" ? "positive" : v === "rich" ? "negative" : v === "fair" ? "info" : "neutral");
type Contract = FuturesBoard["contracts"][number];

function BandBar({ c }: { c: Contract }) {
  const w = c.band.upper - c.band.lower, lo = c.band.lower - w * 0.6, hi = c.band.upper + w * 0.6;
  const pos = (v: number) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;
  const inside = c.band_flag === "inside";
  return <div className={d.band} role="img" aria-label={`Giá ${formatNumber(c.price, 1)}, biên không chênh lệch ${formatNumber(c.band.lower, 1)} đến ${formatNumber(c.band.upper, 1)}`}>
    <div className={d.bandTrack}><i style={{ left: pos(c.band.lower), width: `calc(${pos(c.band.upper)} - ${pos(c.band.lower)})` }}/><b style={{ left: pos(c.price), background: inside ? "var(--positive)" : "var(--neutral)" }}/></div>
    <div className={d.bandScale}><span>{formatNumber(c.band.lower, 1)}</span><span>{formatNumber(c.band.upper, 1)}</span></div></div>;
}

export function DerivativesDesk() {
  return <><PageHeading title="Phòng phái sinh · Pro" description="Giá lý thuyết hợp đồng tương lai VN30F, chứng quyền có bảo đảm và nụ cười biến động."/><Guard><Desk/></Guard></>;
}
function Desk() {
  const fut = useResource(signal => api.futures(signal));
  const cw = useResource(signal => api.cwScreen(signal));
  const smile = useResource(signal => api.smile("FPT", signal));
  const valuation = (p: SmilePoint) => cw.data?.rows.find(r => r.underlying === smile.data?.underlying && r.expiry === p.expiry && Math.abs(r.strike - (p.strike ?? 0)) < 1)?.valuation ?? undefined;
  return <div className={styles.page}>
    <Card tone="info" icon={BarChart3} title="VN30F: giá lý thuyết, basis và biên không chênh lệch">
      <ResourceState {...fut} retry={fut.reload}/>
      {fut.data && <>
        <div className={kit.statGrid}>
          {fut.data.contracts.map(c => <StatCard key={c.symbol} tone={c.band_flag === "inside" ? "positive" : "warn"} label={<>{c.symbol} · {formatDate(c.expiry)}</>} value={formatNumber(c.price, 1)} delta={<>Lý thuyết {formatNumber(c.fair_value, 1)} · basis {formatNumber(c.basis, 1)}</>}>
            <div><Badge tone={c.band_flag === "inside" ? "positive" : "warn"}>{bandFlags[c.band_flag] ?? c.band_flag}{c.band_excess_points ? ` (${formatNumber(c.band_excess_points, 1)} điểm)` : ""}</Badge></div>
            <BandBar c={c}/></StatCard>)}
        </div>
        <Metrics>
          <Metric label={fut.data.assumptions.spot_label.replace(/, dữ liệu tổng hợp/, "")}>{formatNumber(fut.data.assumptions.spot, 2)}</Metric>
          <Metric label="Lãi suất carry">{formatPercent(fut.data.assumptions.carry_rate, 1)}</Metric>
          <Metric label="Chênh lệch kỳ hạn" note={`${fut.data.calendar_spread.near} → ${fut.data.calendar_spread.far}`}>{formatNumber(fut.data.calendar_spread.market, 1)} <span className={kit.muted}>(lý thuyết {formatNumber(fut.data.calendar_spread.fair, 1)})</span></Metric>
        </Metrics>
        <TableWrap label="Hợp đồng VN30F"><table className={kit.table}><thead><tr><th>Hợp đồng</th><th>Đáo hạn</th><th>Giá</th><th>Giá lý thuyết</th><th>Basis</th><th>Lệch lý thuyết</th><th>Biên không chênh lệch</th><th>Carry ngầm định</th><th>Ký quỹ ban đầu</th></tr></thead><tbody>
          {fut.data.contracts.map(c => <tr key={c.symbol}><td>{c.symbol}</td><td>{formatDate(c.expiry)}</td><td>{formatNumber(c.price, 1)}</td><td>{formatNumber(c.fair_value, 1)}</td><td>{formatNumber(c.basis, 1)}</td><td>{formatNumber(c.mispricing, 2)}</td><td>{formatNumber(c.band.lower, 1)} – {formatNumber(c.band.upper, 1)}</td><td>{formatPercent(c.implied_carry, 1)}</td><td>{formatVnd(c.initial_margin_vnd)}</td></tr>)}</tbody></table></TableWrap>
        <Collapsible title="Giả định mô hình"><p className={styles.note}>Giá lý thuyết tính từ chỉ số cơ sở với lãi suất carry {formatPercent(fut.data.assumptions.carry_rate, 1)} một năm, đã trừ cổ tức dự kiến của rổ VN30. Biên không chênh lệch tính từ lãi vay {formatPercent(fut.data.assumptions.borrow_rate, 1)}, lãi gửi {formatPercent(fut.data.assumptions.deposit_rate, 1)} và chi phí giao dịch rổ cổ phiếu. Cận dưới chỉ là cận lý thuyết vì bán khống rổ cổ phiếu bị hạn chế.</p></Collapsible>
      </>}
    </Card>
    <Card tone="model" icon={Layers} title="Chứng quyền có bảo đảm: đắt hay rẻ">
      <ResourceState {...cw} retry={cw.reload}/>
      {cw.data && <>
        <TableWrap label="Chứng quyền có bảo đảm"><table className={kit.table}><thead><tr><th>Mã CW</th><th>CKCS</th><th>Giá thực hiện</th><th>Đáo hạn</th><th>Giá CW</th><th>Premium</th><th>Đòn bẩy hiệu dụng</th><th>IV</th><th>Phân vị IV</th><th>Xác suất ITM</th><th>Định giá</th></tr></thead><tbody>
          {cw.data.rows.map(r => <tr key={r.symbol}><td style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{r.symbol}</td><td>{r.underlying}</td><td>{formatPrice(r.strike)}</td><td>{formatDate(r.expiry)}</td><td>{formatPrice(r.market_price)}</td><td>{formatPercent(r.premium, 1)}</td>
            <td><div className={d.cell}><Meter size="sm" value={r.effective_leverage} max={15} tone="info"/><span>{formatNumber(r.effective_leverage, 1)}x</span></div></td>
            <td>{formatPercent(r.implied_vol, 1)}</td>
            <td><div className={d.cell}><Meter size="sm" value={r.iv_percentile} tone={r.iv_percentile == null ? "neutral" : r.iv_percentile >= 70 ? "negative" : r.iv_percentile <= 30 ? "positive" : "info"}/><span>{formatNumber(r.iv_percentile, 0)}</span></div></td>
            <td>{formatPercent(r.prob_itm, 0)}</td>
            <td>{r.status === "ok" ? <Badge tone={valTone(r.valuation)}>{cwValuation[r.valuation ?? ""] ?? "—"}</Badge> : <Badge tone="neutral">Chưa tính được</Badge>}</td></tr>)}</tbody></table></TableWrap>
        <Collapsible title="Giả định mô hình"><p className={styles.note}>CW được định giá theo cách thanh toán bằng tiền trên giá bình quân 5 phiên của cổ phiếu cơ sở, với lãi suất {formatPercent(cw.data.assumptions.rate, 1)} một năm và cổ tức {formatPercent(cw.data.assumptions.div_yield, 1)}. Biến động tham chiếu đặt riêng cho từng cổ phiếu cơ sở; phân vị IV so với mẫu 250 điểm biến động mô phỏng. Xác suất ITM tính theo trung tính rủi ro, không phải dự báo.</p></Collapsible>
      </>}
    </Card>
    <Card tone="info" icon={LineChart} title={`Nụ cười biến động${smile.data ? ` · ${smile.data.underlying}` : ""}`}>
      <ResourceState {...smile} retry={smile.reload}/>
      {smile.data && <>
        <SmileChart slices={smile.data.slices} points={smile.data.market_points} valuation={valuation}/>
        <Metrics>
          <Metric label="Không chênh lệch butterfly"><Badge tone={smile.data.arbitrage_free ? "positive" : "negative"} icon={Activity}>{smile.data.arbitrage_free ? "Đạt" : "Có vi phạm"}</Badge></Metric>
          <Metric label="Vi phạm calendar">{smile.data.calendar_violations}</Metric>
          <Metric label="Sai số khớp (vol)">{smile.data.slices.map(s => formatPercent(s.rmse_vol, 2)).join(" · ")}</Metric>
        </Metrics>
        <Collapsible title="Giả định mô hình"><p className={styles.note}>Mặt cong biến động được khớp theo SVI bằng bình phương tối thiểu có phạt, với lãi suất {formatPercent(smile.data.assumptions.rate, 1)} một năm. Khi tính các chỉ số Greeks, biến động đọc từ mặt cong và giữ không đổi theo giá thực hiện.</p></Collapsible>
      </>}
    </Card>
  </div>;
}
