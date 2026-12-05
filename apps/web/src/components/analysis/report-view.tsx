"use client";
import type { ReactNode } from "react";
import type { AnalysisReport } from "@/lib/api/types";
import { formatDate, formatNumber, formatPercent, formatPrice, formatVnd, formatVndCompact } from "@/lib/api/format";
import {
  actionNames, actionTone, basel, bindingCaps, calibrationReasons, calibrationStatus, dqIssues, dqStatus, hurstNames, regimeNames,
  regimeStatus, reportStatus, scoreFactorNames, scoreValidationReasons, tierLabels,
} from "@/content/engine-labels";
import { tw } from "@/lib/tailwind";
import { Panel } from "../ui";
import { ModelDisclaimer } from "../model-disclaimer";
import { PriceCone } from "../charts/price-cone";
import styles from "./analysis.module.css";

function Metric({ label, children, note }: { label: string; children: ReactNode; note?: ReactNode }) {
  return <div className={styles.metric}><dt>{label}</dt><dd>{children}</dd>{note && <small>{note}</small>}</div>;
}
const has = (o: object | undefined) => !!o && Object.keys(o).length > 0;
const reasonText = (code: string) => /^INSUFFICIENT_OBS_/.test(code) ? "Chưa đủ quan sát để kiểm định điểm của chính mã (cần ít nhất 250)" : scoreValidationReasons[code] ?? code;
const unavailable = (names: string[], r: AnalysisReport) => <p className={styles.empty}>Chưa tính được mục này.{names.map(n => r.component_errors[n]).filter(Boolean).map((e, i) => <span key={i} className={styles.muted}> {e}.</span>)}</p>;

function Interval({ lo, hi, p }: { lo: number; hi: number; p: number }) {
  return <div className={styles.ci}><svg viewBox="0 0 100 22" preserveAspectRatio="none" role="img" aria-label={`Tần suất ${formatPercent(p, 0)}, khoảng Wilson ${formatPercent(lo, 0)} đến ${formatPercent(hi, 0)}`}>
    <line x1="0" x2="100" y1="11" y2="11" stroke="var(--border)"/><line x1="50" x2="50" y1="4" y2="18" stroke="var(--border)" strokeDasharray="2 2"/>
    <rect x={lo * 100} y="8" width={Math.max(0.5, (hi - lo) * 100)} height="6" fill="var(--accent)" fillOpacity=".35"/>
    <line x1={p * 100} x2={p * 100} y1="3" y2="19" stroke="var(--accent)" strokeWidth="2"/></svg></div>;
}

export function ReportView({ report: r }: { report: AnalysisReport }) {
  const sc = r.scoring, cal = r.calibration, act = r.action;
  const calibrated = cal.status === "calibrated";
  return <div className={styles.report} aria-label={`Báo cáo phân tích ${r.symbol}`}>
    <section className={tw(`panel ${styles.head}`)}>
      <div>
        <h2>{r.symbol}</h2>
        <p>Dữ liệu đến phiên {formatDate(r.as_of)} · Engine {r.engine_version} · Cấu hình {r.config_fingerprint}</p>
        <div className={styles.badges}>
          <span className={styles.badge} data-tone={actionTone[act.label]}>{actionNames[act.label] ?? act.label}</span>
          <span className={styles.badge} data-tone={r.status === "OK" ? "positive" : r.status === "PARTIAL" ? "neutral" : "negative"}>{reportStatus[r.status] ?? r.status}</span>
          <span className={styles.badge} data-tone={calibrated ? "positive" : "neutral"}>{calibrationStatus[cal.status] ?? cal.label}</span>
        </div>
        {act.reasons.length > 0 && <ul className={styles.reasonList}>{act.reasons.map(x => <li key={x.code}>{x.text}</li>)}</ul>}
      </div>
      <div className={styles.score}>
        <strong>{sc.score == null ? "—" : formatNumber(sc.score, 0)}</strong>
        <span>Điểm /100 · {sc.score_kind === "validated" ? "đã kiểm định" : "điểm mô tả"}</span>
        {sc.percentile_vs_own_history != null && <span style={{ display: "block", marginTop: 4 }}>Phân vị so với lịch sử chính mã: {formatNumber(sc.percentile_vs_own_history, 0)}</span>}
      </div>
    </section>

    {!calibrated && <p className={`${styles.note} ${styles.noteWarn}`} role="note"><b>Chưa hiệu chỉnh.</b> {cal.label === "model not calibrated" ? "Mô hình chưa được hiệu chỉnh" : cal.label}: các khoảng giá và xác suất bên dưới mô tả hành vi lịch sử, chưa đủ cơ sở dùng như dự báo.{cal.reasons.length > 0 && <> Lý do: {cal.reasons.map(c => calibrationReasons[c] ?? c).join("; ")}.</>}</p>}
    {r.status === "DATA_QUALITY_FAIL" && <p className={`${styles.note} ${styles.noteBad}`} role="alert">Dữ liệu không đạt cổng chất lượng nên các mục tính toán bị bỏ qua.</p>}

    <div className={styles.grid}>
      <Panel title="Chất lượng dữ liệu"><div className={styles.body}>
        <dl className={styles.metrics}>
          <Metric label="Trạng thái"><span className={r.data_quality.status === "PASS" ? styles.positive : r.data_quality.status === "FAIL" ? styles.negative : styles.neutral}>{dqStatus[r.data_quality.status] ?? r.data_quality.status}</span></Metric>
          <Metric label="Điểm chất lượng">{formatNumber(r.data_quality.score, 0)}/100</Metric>
          <Metric label="Số phiên">{formatNumber(r.data_quality.n_rows)}</Metric>
          <Metric label="Phiên khóa trần / sàn">{r.data_quality.n_lock_ceiling} / {r.data_quality.n_lock_floor}</Metric>
        </dl>
        {r.data_quality.issues.length > 0 && <p className={styles.note}>{r.data_quality.issues.map(i => dqIssues[i] ?? i).join(" · ")}</p>}
        {r.data_quality.fail_reasons.length > 0 && <p className={`${styles.note} ${styles.noteBad}`}>{r.data_quality.fail_reasons.join(" · ")}</p>}
        {r.data_quality.flags.length > 0 && <p className={styles.note}>{r.data_quality.flags.map(i => dqIssues[i] ?? i).join(" · ")}</p>}
      </div></Panel>

      <Panel title="Thanh khoản và chi phí"><div className={styles.body}>
        {has(r.liquidity) ? <dl className={styles.metrics}>
          <Metric label="Hạng thanh khoản">{r.liquidity.tier}</Metric>
          <Metric label="GTGD 20 phiên">{formatVndCompact(r.liquidity.adv20_vnd)}</Metric>
          <Metric label="KLGD trung bình">{formatNumber(r.liquidity.avg_volume20)}</Metric>
          <Metric label="Giao dịch được">{r.liquidity.tradable ? "Có" : "Không"} <span className={styles.muted}>({r.liquidity.traded_days_20}/20 phiên có giao dịch)</span></Metric>
        </dl> : unavailable(["liquidity"], r)}
        {has(r.costs) && <dl className={styles.metrics}>
          <Metric label="Chi phí khứ hồi">{formatNumber(r.costs.roundtrip_bps, 0)} bps</Metric>
          <Metric label="Hòa vốn gộp">{formatPercent(r.costs.breakeven_gross_return, 2)}</Metric>
          <Metric label="Phí / thuế / trượt giá" note="mỗi chiều">{r.costs.commission_bps_per_side} / {r.costs.sell_tax_bps} / {r.costs.slippage_bps_per_side} bps</Metric>
        </dl>}
        {has(r.costs) && !r.costs.verified && <p className={styles.note}>Biểu phí và trượt giá là giả định cấu hình, chưa đối chiếu văn bản gốc.</p>}
        {r.liquidity.reasons && r.liquidity.reasons.length > 0 && <p className={styles.note}>{r.liquidity.reasons.join(" · ")}</p>}
      </div></Panel>
    </div>

    <div className={styles.grid}>
      <Panel title="Biến động GJR-GARCH"><div className={styles.body}>
        {has(r.volatility) && r.volatility.model ? <>
          <dl className={styles.metrics}>
            <Metric label="Sigma phiên kế tiếp">{formatPercent(r.volatility.next_day_sigma, 2)}</Metric>
            <Metric label="Quy năm">{formatPercent(r.volatility.next_day_sigma_annualized, 1)}</Metric>
            <Metric label="Phân vị so với lịch sử OOS" note={`${formatNumber(r.volatility.n_oos)} quan sát`}>{formatNumber(r.volatility.sigma_percentile_vs_oos_history, 0)}</Metric>
            <Metric label="Mô hình">{r.volatility.model.kind === "gjr_garch_t" ? "GJR-GARCH(1,1) Student-t" : r.volatility.model.kind}</Metric>
            <Metric label="Persistence">{formatNumber(r.volatility.model.persistence, 3)}</Metric>
            <Metric label="α / β / γ">{formatNumber(r.volatility.model.alpha, 3)} / {formatNumber(r.volatility.model.beta, 3)} / {formatNumber(r.volatility.model.gamma, 3)}</Metric>
            <Metric label="Bậc tự do ν">{formatNumber(r.volatility.model.nu, 1)}</Metric>
            <Metric label="Lần fit lại" note={`${r.volatility.n_fallback_ewma} lần dùng EWMA thay thế`}>{r.volatility.n_refits}</Metric>
          </dl>
          {r.volatility.model.fallback_reason && <p className={styles.note}>Mô hình dự phòng: {r.volatility.model.fallback_reason}</p>}
          {r.volatility.warning && <p className={styles.note}>{r.volatility.warning}</p>}
        </> : unavailable(["volatility"], r)}
      </div></Panel>

      <Panel title="Chế độ thị trường (HMM)"><div className={styles.body}>
        {has(r.regime) && r.regime.current_state ? <>
          <dl className={styles.metrics}>
            <Metric label="Trạng thái hiện tại">{regimeNames[r.regime.current_state] ?? r.regime.current_state}</Metric>
            <Metric label="Số trạng thái" note={r.regime.bic_by_k ? `BIC: ${Object.entries(r.regime.bic_by_k as Record<string, number>).map(([k, v]) => `K=${k}: ${formatNumber(v, 0)}`).join(" · ")}` : undefined}>{r.regime.fallback ? "—" : r.regime.k}</Metric>
            <Metric label="Số quan sát">{formatNumber(r.regime.n_obs)}</Metric>
            <Metric label="Loại xác suất">{r.regime.probability_kind === "filtered" ? "Filtered (chỉ dùng dữ liệu đến hiện tại)" : "Theo quy tắc"}</Metric>
          </dl>
          {r.regime.fallback ? <p className={`${styles.note} ${styles.noteWarn}`}>{regimeStatus[r.regime.status ?? ""] ?? "Dùng quy tắc thay cho HMM."} {typeof r.regime.fallback_reason === "string" ? `(${r.regime.fallback_reason})` : ""}</p> : r.regime.filtered_probabilities && <div aria-label="Xác suất filtered theo trạng thái">{Object.entries(r.regime.filtered_probabilities).sort((a, b) => b[1] - a[1]).map(([k, v]) => <div key={k} className={styles.bar}><span>{regimeNames[k] ?? k}</span><div><i style={{ width: `${v * 100}%` }}/></div><span>{formatPercent(v, 1)}</span></div>)}</div>}
          {r.regime.low_confidence && <p className={styles.note}>Độ tin cậy nhận diện trạng thái thấp.</p>}
          {r.regime.state_stats && r.regime.state_stats.length > 0 && <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Trạng thái</th><th>Chiếm tỷ lệ</th><th>Kéo dài (phiên)</th><th>Lợi suất TB/ngày</th><th>Độ lệch chuẩn</th></tr></thead><tbody>{r.regime.state_stats.map(s => <tr key={s.label}><td>{regimeNames[s.label] ?? s.label}</td><td>{formatPercent(s.occupancy, 1)}</td><td>{formatNumber(s.expected_duration_days, 1)}</td><td>{formatPercent(s.mean_return, 3)}</td><td>{formatPercent(s.return_std, 2)}</td></tr>)}</tbody></table></div>}
        </> : unavailable(["regime"], r)}
        {has(r.market_regime) && <dl className={styles.metrics}>
          <Metric label="VNINDEX">{regimeNames[r.market_regime.label ?? ""] ?? r.market_regime.label}</Metric>
          <Metric label="Lợi suất 5 / 20 phiên">{formatPercent(r.market_regime.ret_5d, 2, true)} / {formatPercent(r.market_regime.ret_20d, 2, true)}</Metric>
          <Metric label="MA20 / MA50">{formatNumber(r.market_regime.ma20, 0)} / {formatNumber(r.market_regime.ma50, 0)}</Metric>
        </dl>}
      </div></Panel>
    </div>

    <Panel title="Nón giá (FHS) và khoảng conformal"><div className={styles.body}>
      {r.forecast.cone && r.forecast.last_close != null ? <>
        <PriceCone lastClose={r.forecast.last_close} path={r.forecast.cone.path}/>
        <div className={styles.legend}><span><i style={{ background: "var(--positive)" }}/>Phân vị 95</span><span><i style={{ background: "var(--accent)" }}/>Trung vị</span><span><i style={{ background: "var(--negative)" }}/>Phân vị 5</span><span>Giá đóng cửa gần nhất {formatPrice(r.forecast.last_close)} · drift {r.forecast.drift_kind === "zero" ? "bằng 0" : r.forecast.drift_kind} · biên độ ±{formatPercent(r.forecast.price_limit_pct, 0)}</span></div>
        <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Số phiên</th><th>P5</th><th>P50</th><th>P95</th><th>Conformal 90%</th><th>Độ phủ kiểm tra</th></tr></thead><tbody>
          {Object.entries(r.forecast.cone.horizons).map(([h, v]) => { const c = r.forecast.conformal?.find(x => String(x.horizon) === h); const cc = c?.coverage_check; return <tr key={h}><td>{h}</td><td>{formatPrice(v.p5)}</td><td>{formatPrice(v.p50)}</td><td>{formatPrice(v.p95)}</td><td>{c ? `${formatPrice(c.lower)} – ${formatPrice(c.upper)}` : "—"}</td><td className={cc ? (cc.within_tolerance ? styles.positive : styles.negative) : undefined}>{cc ? `${formatPercent(cc.coverage, 1)} / ${formatPercent(cc.nominal, 0)}` : "—"}</td></tr>; })}</tbody></table></div>
        {r.forecast.arima_test && <p className={styles.note}>ARIMA{JSON.stringify(r.forecast.arima_test.order).replace(/\[/, "(").replace(/\]/, ")")} {r.forecast.arima_test.beats_random_walk ? "tốt hơn" : "không tốt hơn"} bước ngẫu nhiên (Diebold-Mariano {formatNumber(r.forecast.arima_test.dm_stat, 2)}, p = {formatNumber(r.forecast.arima_test.p_value, 3)}, n = {r.forecast.arima_test.n_eval}).</p>}
      </> : unavailable(["forecast", "volatility"], r)}
    </div></Panel>

    <Panel title="Kiểm định VaR và hiệu chỉnh"><div className={styles.body}>
      <p className={`${styles.note} ${calibrated ? "" : styles.noteWarn}`}><b>{calibrationStatus[cal.status] ?? cal.label}.</b> {cal.reasons.length ? cal.reasons.map(c => calibrationReasons[c] ?? c).join("; ") + "." : calibrated ? "Mọi kiểm định hậu nghiệm đều đạt." : "Chưa có kiểm định hậu nghiệm."}</p>
      {r.backtests.var && r.backtests.var.length > 0 ? <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Mức VaR</th><th>Số quan sát</th><th>Vượt VaR (kỳ vọng)</th><th>Tỷ lệ vượt</th><th>Kupiec p</th><th>Độc lập p</th><th>Có điều kiện p</th><th>Basel</th><th>Kết quả</th></tr></thead><tbody>
        {r.backtests.var.map(v => <tr key={v.level}><td>{formatPercent(v.level, 0)}</td><td>{v.n}</td><td>{v.exceedances} ({formatNumber(v.expected, 1)})</td><td>{formatPercent(v.rate, 2)}</td><td>{formatNumber(v.kupiec_p, 3)}</td><td>{formatNumber(v.independence_p, 3)}</td><td>{formatNumber(v.cc_p, 3)}</td><td>{basel[v.basel_zone] ?? v.basel_zone}</td><td className={v.status === "pass" ? styles.positive : styles.negative}>{v.status === "pass" ? "Đạt" : "Không đạt"}</td></tr>)}</tbody></table></div>
        : <p className={styles.empty}>Chưa chạy được kiểm định VaR (Kupiec, Christoffersen).{r.component_errors.backtests ? ` ${r.component_errors.backtests}.` : ""}</p>}
      {r.backtests.conformal_coverage && r.backtests.conformal_coverage.length > 0 && <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Conformal, số phiên</th><th>Độ phủ thực</th><th>Danh nghĩa</th><th>Khoảng tin cậy độ phủ</th><th>Số mẫu kiểm tra</th><th>Kết quả</th></tr></thead><tbody>
        {r.backtests.conformal_coverage.map(c => <tr key={c.horizon}><td>{c.horizon}</td><td>{formatPercent(c.coverage, 1)}</td><td>{formatPercent(c.nominal, 0)}</td><td>{formatPercent(c.ci[0], 1)} – {formatPercent(c.ci[1], 1)}</td><td>{c.n_test}</td><td className={c.within_tolerance ? styles.positive : styles.negative}>{c.within_tolerance ? "Trong dung sai" : "Lệch"}</td></tr>)}</tbody></table></div>}
    </div></Panel>

    <Panel title="Xác suất tần suất thực nghiệm"><div className={styles.body}>
      {r.probability.by_horizon && r.probability.by_horizon.length > 0 ? <>
        <p className={styles.note}>Đây là tần suất giá tăng sau N phiên trong lịch sử chính mã, kèm khoảng tin cậy Wilson 95%. Không phải xác suất dự báo.</p>
        <div>{r.probability.by_horizon.map(h => <div key={h.horizon} className={styles.probRow}><b>{h.horizon} phiên</b><div className={styles.probCells}>
          <div><b>{formatPercent(h.unconditional.p, 0)}</b><Interval lo={h.unconditional.ci95[0]} hi={h.unconditional.ci95[1]} p={h.unconditional.p}/><small>Mọi điểm: {h.unconditional.k}/{h.unconditional.n} (thưa hoá từ {h.unconditional.n_raw}) · Wilson {formatPercent(h.unconditional.ci95[0], 0)}–{formatPercent(h.unconditional.ci95[1], 0)}</small></div>
          <div>{h.current_setup_known && h.similar.status === "ok" ? <><b>{formatPercent(h.similar.p, 0)}</b><Interval lo={h.similar.ci95[0]} hi={h.similar.ci95[1]} p={h.similar.p}/><small>Setup tương tự: {h.similar.k}/{h.similar.n} (thưa hoá từ {h.similar.n_raw}) · Wilson {formatPercent(h.similar.ci95[0], 0)}–{formatPercent(h.similar.ci95[1], 0)}</small></> : <small>Chưa xác định được setup hiện tại hoặc chưa đủ mẫu tương tự.</small>}</div>
        </div></div>)}</div>
        {r.probability.calibration && <p className={styles.note}>Hiệu chỉnh xác suất: {r.probability.calibration.status === "ok" ? `Brier ${formatNumber(r.probability.calibration.brier, 3)}, ECE ${formatNumber(r.probability.calibration.ece, 3)}, độ dốc ${formatNumber(r.probability.calibration.reliability_slope, 2)}; ${r.probability.calibration.passes_gate ? "đạt" : "chưa đạt"} cổng hiệu chỉnh (${r.probability.calibration.n} quan sát).` : "chưa đủ dữ liệu để kiểm định."}</p>}
      </> : unavailable(["probability"], r)}
    </div></Panel>

    <div className={styles.grid}>
      <Panel title="Kế hoạch giao dịch"><div className={styles.body}>
        {has(r.risk_plan) && r.risk_plan.entry != null ? <>
          <dl className={styles.metrics}>
            <Metric label="Giá vào tham chiếu">{formatPrice(r.risk_plan.entry)}</Metric>
            <Metric label="Cắt lỗ" note={`ATR ${formatPercent(r.risk_plan.atr_pct, 2)}`}><span className={styles.negative}>{formatPrice(r.risk_plan.stop)}</span></Metric>
            <Metric label="Mục tiêu"><span className={styles.positive}>{formatPrice(r.risk_plan.target)}</span></Metric>
            <Metric label="Lãi / lỗ kỳ vọng (R:R)">{formatNumber(r.risk_plan.reward_risk, 2)}</Metric>
            <Metric label="Khối lượng" note={r.risk_plan.sizing ? bindingCaps[r.risk_plan.sizing.binding_cap] ?? r.risk_plan.sizing.binding_cap : undefined}>{formatNumber(r.risk_plan.sizing?.shares)} cp</Metric>
            <Metric label="Giá trị vị thế" note={`Vốn tham chiếu ${formatVndCompact(r.risk_plan.account_size_vnd)}`}>{formatVndCompact(r.risk_plan.sizing?.value_vnd)}</Metric>
            <Metric label="Rủi ro tối đa" note={`${formatVnd(r.risk_plan.sizing?.risk_per_share)}/cp`}>{formatVndCompact(r.risk_plan.sizing?.risk_amount_vnd)}</Metric>
            <Metric label="Trần / sàn phiên kế tiếp">{formatPrice(r.risk_plan.ceiling_price)} / {formatPrice(r.risk_plan.floor_price)}</Metric>
            <Metric label="Thanh toán · số phiên thoát">{r.risk_plan.settlement} · {r.risk_plan.exit_days}</Metric>
          </dl>
          {r.risk_plan.flags && r.risk_plan.flags.length > 0 && <p className={styles.note}>{r.risk_plan.flags.join(" · ")}</p>}
          {r.structure.support_resistance && <p className={styles.hint}>Hỗ trợ gần nhất {formatPrice(r.structure.support_resistance.support?.price)} · Kháng cự gần nhất {formatPrice(r.structure.support_resistance.resistance?.price)} · Hurst: {hurstNames[r.structure.hurst_regime ?? "UNKNOWN"] ?? r.structure.hurst_regime}</p>}
        </> : unavailable(["risk_plan"], r)}
      </div></Panel>

      <Panel title="Điểm và nhãn"><div className={styles.body}>
        {sc.score != null && sc.factors_unit ? <>
          <dl className={styles.metrics}>
            <Metric label="Điểm" note={sc.score_kind === "validated" ? "Đã qua cổng kiểm định điểm" : "Điểm mô tả, chưa qua kiểm định"}>{formatNumber(sc.score, 1)}</Metric>
            <Metric label="Điểm thô × hệ số chế độ">{formatNumber(sc.raw_score, 1)} × {formatNumber(sc.regime_multiplier, 2)}</Metric>
            <Metric label="Loại điểm"><span className={styles.badge} data-tone={sc.score_kind === "validated" ? "positive" : undefined}>{sc.score_kind === "validated" ? "validated" : "descriptive"}</span></Metric>
          </dl>
          <div>{Object.entries(sc.factors_unit).map(([k, v]) => <div key={k} className={styles.bar}><span title={scoreFactorNames[k] ?? k} style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{scoreFactorNames[k] ?? k}</span><div><i style={{ width: `${Math.max(0, Math.min(1, v)) * 100}%` }}/></div><span>{formatNumber(v * 100, 0)}</span></div>)}</div>
          {sc.score_note && <p className={styles.note}>{sc.score_note}</p>}
          {sc.validation && <p className={`${styles.note} ${sc.validation.passed ? "" : styles.noteWarn}`}>Kiểm định điểm của chính mã: {sc.validation.passed ? "đạt" : "chưa đạt"}{sc.validation.n ? ` · ${sc.validation.n} quan sát, ${sc.validation.n_folds} fold, IC trung bình ${formatNumber(sc.validation.mean_ic, 3)}, NW t ${formatNumber(sc.validation.nw_t, 2)}` : ""}.{sc.validation.reasons?.length ? ` ${sc.validation.reasons.map(reasonText).join("; ")}.` : ""}</p>}
        </> : unavailable(["scoring"], r)}
        <p className={styles.hint}>Nhãn hành động trung tính; không phải khuyến nghị mua hay bán. Mức bằng chứng: {tierLabels.DESCRIPTIVE.name.toLowerCase()} trừ khi điểm có nhãn validated.</p>
      </div></Panel>
    </div>

    {Object.keys(r.component_errors).length > 0 && <Panel title="Thành phần không chạy được"><div className={styles.body}>
      <ul className={styles.errors}>{Object.entries(r.component_errors).map(([name, msg]) => <li key={name}><code>{name}</code> <span>{msg.startsWith("DEPENDENCY_FAILED:") ? `Phụ thuộc vào thành phần lỗi: ${msg.slice("DEPENDENCY_FAILED:".length).split(",").join(", ")}` : msg}</span></li>)}</ul>
    </div></Panel>}
    <ModelDisclaimer kind="quant"/>
  </div>;
}
