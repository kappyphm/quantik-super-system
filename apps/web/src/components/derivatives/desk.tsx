"use client";
import { api } from "@/lib/api/client";
import { formatDate, formatNumber, formatPercent, formatPrice, formatVnd } from "@/lib/api/format";
import { bandFlags, cwValuation } from "@/content/engine-labels";
import { Guard } from "../account/session";
import { ResourceState, useResource } from "../account/common";
import { PageHeading, Panel } from "../ui";
import { SmileChart } from "../charts/smile-chart";
import styles from "../analysis/analysis.module.css";

const tone = (flag: string) => (flag === "inside" ? styles.positive : styles.neutral);
const valTone = (v: string | null) => (v === "cheap" ? styles.positive : v === "rich" ? styles.negative : undefined);

export function DerivativesDesk() {
  return <><PageHeading title="Phòng phái sinh · Pro" description="Giá lý thuyết hợp đồng tương lai VN30F, chứng quyền có bảo đảm và nụ cười biến động."/><Guard><Desk/></Guard></>;
}
function Desk() {
  const fut = useResource(signal => api.futures(signal));
  const cw = useResource(signal => api.cwScreen(signal));
  const smile = useResource(signal => api.smile("FPT", signal));
  return <div className={styles.page}>
    <Panel title="VN30F: giá lý thuyết, basis và biên không chênh lệch"><div className={styles.body}>
      <ResourceState {...fut} retry={fut.reload}/>
      {fut.data && <>
        <dl className={styles.metrics}>
          <Metric label={fut.data.assumptions.spot_label}>{formatNumber(fut.data.assumptions.spot, 2)}</Metric>
          <Metric label="Lãi suất carry">{formatPercent(fut.data.assumptions.carry_rate, 1)}</Metric>
          <Metric label="Chênh lệch kỳ hạn" note={`${fut.data.calendar_spread.near} → ${fut.data.calendar_spread.far}`}>{formatNumber(fut.data.calendar_spread.market, 1)} <span className={styles.muted}>(lý thuyết {formatNumber(fut.data.calendar_spread.fair, 1)})</span></Metric>
        </dl>
        <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Hợp đồng</th><th>Đáo hạn</th><th>Giá</th><th>Giá lý thuyết</th><th>Basis</th><th>Lệch so với lý thuyết</th><th>Biên không chênh lệch</th><th>Vị trí</th><th>Carry ngầm định</th><th>Ký quỹ ban đầu</th></tr></thead><tbody>
          {fut.data.contracts.map(c => <tr key={c.symbol}><td>{c.symbol}</td><td>{formatDate(c.expiry)}</td><td>{formatNumber(c.price, 1)}</td><td>{formatNumber(c.fair_value, 1)}</td><td>{formatNumber(c.basis, 1)}</td><td>{formatNumber(c.mispricing, 2)}</td><td>{formatNumber(c.band.lower, 1)} – {formatNumber(c.band.upper, 1)}</td><td className={tone(c.band_flag)}>{bandFlags[c.band_flag] ?? c.band_flag}{c.band_excess_points ? ` (${formatNumber(c.band_excess_points, 1)} điểm)` : ""}</td><td>{formatPercent(c.implied_carry, 1)}</td><td>{formatVnd(c.initial_margin_vnd)}</td></tr>)}</tbody></table></div>
        {fut.data.assumptions.notes.map(n => <p key={n} className={styles.note}>{n}</p>)}
      </>}
    </div></Panel>
    <Panel title="Chứng quyền có bảo đảm: đắt hay rẻ"><div className={styles.body}>
      <ResourceState {...cw} retry={cw.reload}/>
      {cw.data && <>
        <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Mã CW</th><th>CKCS</th><th>Giá thực hiện</th><th>Đáo hạn</th><th>Giá CW</th><th>Premium</th><th>Hòa vốn</th><th>Đòn bẩy hiệu dụng</th><th>IV</th><th>Vol tham chiếu</th><th>Phân vị IV</th><th>Xác suất ITM</th><th>Định giá</th></tr></thead><tbody>
          {cw.data.rows.map(r => <tr key={r.symbol}><td>{r.symbol}</td><td>{r.underlying}</td><td>{formatPrice(r.strike)}</td><td>{formatDate(r.expiry)}</td><td>{formatPrice(r.market_price)}</td><td>{formatPercent(r.premium, 1)}</td><td>{formatPrice(r.breakeven_price)}</td><td>{formatNumber(r.effective_leverage, 1)}x</td><td>{formatPercent(r.implied_vol, 1)}</td><td>{formatPercent(r.reference_vol, 0)}</td><td>{formatNumber(r.iv_percentile, 0)}</td><td>{formatPercent(r.prob_itm, 0)}</td><td className={valTone(r.valuation)}>{r.status === "ok" ? (cwValuation[r.valuation ?? ""] ?? "—") : "Chưa tính được"}</td></tr>)}</tbody></table></div>
        <p className={styles.note}>{cw.data.assumptions.model}. {cw.data.assumptions.reference_vol_note.replace(/\.$/, "")}. Xác suất ITM theo trung tính rủi ro, không phải dự báo.</p>
      </>}
    </div></Panel>
    <Panel title={`Nụ cười biến động SVI${smile.data ? ` · ${smile.data.underlying}` : ""}`}><div className={styles.body}>
      <ResourceState {...smile} retry={smile.reload}/>
      {smile.data && <>
        <SmileChart slices={smile.data.slices} points={smile.data.market_points}/>
        <dl className={styles.metrics}>
          <Metric label="Không chênh lệch butterfly">{smile.data.arbitrage_free ? "Đạt" : "Có vi phạm"}</Metric>
          <Metric label="Vi phạm calendar">{smile.data.calendar_violations}</Metric>
          <Metric label="Sai số RMSE (vol)">{smile.data.slices.map(s => formatPercent(s.rmse_vol, 2)).join(" · ")}</Metric>
        </dl>
        {smile.data.assumptions.notes.map(n => <p key={n} className={styles.note}>{n}</p>)}
      </>}
    </div></Panel>
  </div>;
}
function Metric({ label, children, note }: { label: string; children: React.ReactNode; note?: string }) {
  return <div className={styles.metric}><dt>{label}</dt><dd>{children}</dd>{note && <small>{note}</small>}</div>;
}
