"use client";
import { Activity, AlertTriangle, CircleDollarSign, Database, Gauge, LineChart, ListChecks, Percent, ShieldCheck, Target, Waves, Wallet } from "lucide-react";
import type { ReactNode } from "react";
import type { AnalysisReport } from "@/lib/api/types";
import { formatDate, formatNumber, formatPercent, formatPrice, formatVnd, formatVndCompact } from "@/lib/api/format";
import {
  actionNames, basel, bindingCaps, calibrationReasons, calibrationStatus, dqIssues, dqStatus, hurstNames, regimeNames,
  regimeStatus, reportStatus, scoreFactorNames, scoreValidationReasons,
} from "@/content/engine-labels";
import { ModelDisclaimer } from "../model-disclaimer";
import { PriceCone } from "../charts/price-cone";
import { Badge, Card, Collapsible, Meter, Metric, Metrics, Notice, ScoreRing, StatCard, TableWrap, Tip, bandTone, kit, type Tone } from "../kit/kit";
import styles from "./analysis.module.css";

const actionBadge: Record<string, Tone> = { TICH_CUC: "positive", THEO_DOI: "info", THAN_TRONG: "warn", RUI_RO_CAO: "negative", KHONG_DU_DIEU_KIEN: "neutral" };
const regimeColor: Record<string, string> = { BULL: "var(--positive)", SIDEWAYS: "var(--neutral)", BEAR: "var(--negative)", CRISIS: "var(--negative)", WEAK: "var(--neutral)", NEUTRAL: "var(--info)" };
const regimeTone: Record<string, Tone> = { BULL: "positive", SIDEWAYS: "warn", BEAR: "negative", CRISIS: "negative", WEAK: "warn", NEUTRAL: "info" };
const has = (o: object | undefined) => !!o && Object.keys(o).length > 0;
const reasonText = (code: string) => /^INSUFFICIENT_OBS_/.test(code) ? "Chưa đủ quan sát để kiểm định điểm của chính mã (cần ít nhất 250)" : scoreValidationReasons[code] ?? code;
const unavailable = (names: string[], r: AnalysisReport) => <p className={styles.empty}>Chưa tính được mục này.{names.map(n => r.component_errors[n]).filter(Boolean).map((e, i) => <span key={i}> {e}.</span>)}</p>;
const pass = (ok: boolean, yes: string, no: string) => <Badge tone={ok ? "positive" : "negative"}>{ok ? yes : no}</Badge>;

function Interval({ lo, hi, p }: { lo: number; hi: number; p: number }) {
  return <div className={styles.ci}><svg viewBox="0 0 100 22" preserveAspectRatio="none" role="img" aria-label={`Tần suất ${formatPercent(p, 0)}, khoảng Wilson ${formatPercent(lo, 0)} đến ${formatPercent(hi, 0)}`}>
    <line x1="0" x2="100" y1="11" y2="11" stroke="var(--border-strong)"/><line x1="50" x2="50" y1="4" y2="18" stroke="var(--border-strong)" strokeDasharray="2 2"/>
    <rect x={lo * 100} y="7" width={Math.max(0.8, (hi - lo) * 100)} height="8" rx="2" fill="var(--cyan)" fillOpacity=".4"/>
    <line x1={p * 100} x2={p * 100} y1="3" y2="19" stroke="var(--cyan)" strokeWidth="2.5"/></svg></div>;
}
const toc = [["dq", "Chất lượng dữ liệu", "var(--cyan)"], ["vol", "Biến động", "var(--model)"], ["regime", "Chế độ thị trường", "var(--info)"], ["cone", "Nón giá", "var(--info)"], ["plan", "Kế hoạch giao dịch", "var(--accent)"], ["prob", "Xác suất lịch sử", "var(--cyan)"], ["score", "Điểm và nhãn", "var(--positive)"], ["tech", "Chi tiết kỹ thuật", "var(--muted)"]] as const;

function Ladder({ plan }: { plan: AnalysisReport["risk_plan"] }) {
  const e = plan.entry!;
  const pct = (v?: number | null) => v == null ? undefined : `${v >= e ? "+" : ""}${formatNumber(((v - e) / e) * 100, 1)}% so với giá vào`;
  const rungs = [
    { key: "ceil", label: "Giá trần phiên kế tiếp", v: plan.ceiling_price, c: "var(--muted)" },
    { key: "target", label: "Mục tiêu", v: plan.target, c: "var(--positive)" },
    { key: "entry", label: "Giá vào tham chiếu", v: plan.entry, c: "var(--accent)" },
    { key: "stop", label: "Cắt lỗ", v: plan.stop, c: "var(--negative)" },
    { key: "floor", label: "Giá sàn phiên kế tiếp", v: plan.floor_price, c: "var(--muted)" },
  ].filter(x => x.v != null).sort((a, b) => b.v! - a.v!);
  return <div className={styles.ladder} role="list" aria-label="Thang giá của kế hoạch">{rungs.map(x => <div key={x.key} role="listitem" className={styles.rung} data-key={x.key} style={{ ["--c" as string]: x.c }}>
    <span>{x.label}</span><b>{formatPrice(x.v)}</b>{x.key !== "entry" && <small>{pct(x.v)}</small>}</div>)}</div>;
}

export function ReportView({ report: r }: { report: AnalysisReport }) {
  const sc = r.scoring, cal = r.calibration, act = r.action;
  const calibrated = cal.status === "calibrated";
  const tone = actionBadge[act.label] ?? "neutral";
  const rg = r.regime, probs = rg.filtered_probabilities ? Object.entries(rg.filtered_probabilities).sort((a, b) => b[1] - a[1]) : [];
  const conformal = (r.forecast.conformal ?? []).filter(c => c.status === "ok").map(c => ({ horizon: c.horizon, lower: c.lower, upper: c.upper }));
  const dqTone: Tone = r.data_quality.status === "PASS" ? "positive" : r.data_quality.status === "FAIL" ? "negative" : "warn";
  return <div className={styles.layout}>
    <nav className={styles.toc} aria-label="Mục lục báo cáo"><strong>Trong báo cáo</strong>{toc.map(([id, label, c]) => <a key={id} href={`#${id}`} style={{ ["--c" as string]: c }}><i/>{label}</a>)}</nav>
    <div className={styles.report} aria-label={`Báo cáo phân tích ${r.symbol}`}>
      <section className={styles.hero}>
        <div>
          <h2>{r.symbol}</h2>
          <p>Dữ liệu đến phiên {formatDate(r.as_of)}</p>
          <div className={styles.heroBadges}>
            <Badge tone={tone} size="lg" icon={tone === "negative" ? AlertTriangle : tone === "positive" ? ShieldCheck : Activity}>{actionNames[act.label] ?? act.label}</Badge>
            <Badge tone={r.status === "OK" ? "positive" : r.status === "PARTIAL" ? "warn" : "negative"}>{reportStatus[r.status] ?? r.status}</Badge>
            {calibrated && <Badge tone="positive" icon={ShieldCheck}>{calibrationStatus[cal.status]}</Badge>}
          </div>
          {act.reasons.length > 0 && <ul className={styles.heroReasons}>{act.reasons.map(x => <li key={x.code}>{x.text}</li>)}</ul>}
        </div>
        <div className={styles.heroScore}>
          <ScoreRing value={sc.score} size={150} caption={sc.score_kind === "validated" ? "đã kiểm định" : "điểm mô tả"}/>
          {sc.percentile_vs_own_history != null && <span>Phân vị so với lịch sử chính mã: <b className="mono">{formatNumber(sc.percentile_vs_own_history, 0)}</b></span>}
        </div>
      </section>

      {!calibrated && <Notice tone="warn" icon={AlertTriangle} role="note"><b>Chưa hiệu chỉnh.</b> Các khoảng giá và xác suất trong báo cáo mô tả hành vi lịch sử, chưa đủ cơ sở dùng như dự báo.{cal.reasons.length > 0 && <> Lý do: {cal.reasons.map(c => calibrationReasons[c] ?? c).join("; ")}.</>}</Notice>}
      {r.status === "DATA_QUALITY_FAIL" && <Notice tone="negative" icon={AlertTriangle} role="alert">Dữ liệu không đạt cổng chất lượng nên các mục tính toán bị bỏ qua.</Notice>}

      <div className={kit.statGrid}>
        <StatCard icon={CircleDollarSign} tone="info" label="Giá đóng cửa gần nhất" value={r.forecast.last_close != null ? formatPrice(r.forecast.last_close) : "—"} unit="₫" hint={r.forecast.price_limit_pct != null ? `Biên độ ±${formatPercent(r.forecast.price_limit_pct, 0)}` : undefined}/>
        <StatCard icon={Waves} tone={regimeTone[rg.current_state ?? ""] ?? "info"} label="Chế độ thị trường" value={rg.current_state ? regimeNames[rg.current_state] ?? rg.current_state : "—"} hint={has(r.market_regime) ? `VNINDEX: ${regimeNames[r.market_regime.label ?? ""] ?? r.market_regime.label}` : undefined}/>
        <StatCard icon={Gauge} tone="model" label="Biến động quy năm" value={r.volatility.next_day_sigma_annualized != null ? formatPercent(r.volatility.next_day_sigma_annualized, 1) : "—"} hint={r.volatility.next_day_sigma != null ? `Sigma phiên kế tiếp ${formatPercent(r.volatility.next_day_sigma, 2)}` : undefined}/>
        <StatCard icon={Wallet} tone="accent" accent label="Khối lượng gợi ý" value={r.risk_plan.sizing ? formatNumber(r.risk_plan.sizing.shares) : "—"} unit="cp" hint={r.risk_plan.sizing ? `Giá trị ${formatVndCompact(r.risk_plan.sizing.value_vnd)}` : undefined}/>
      </div>

      <div className={styles.grid2}>
        <Card id="dq" tone="cyan" icon={Database} title="Chất lượng dữ liệu" action={<Badge tone={dqTone}>{dqStatus[r.data_quality.status] ?? r.data_quality.status}</Badge>}>
          <Meter label="Điểm chất lượng" valueText={`${formatNumber(r.data_quality.score, 0)}/100`} value={r.data_quality.score} tone={bandTone(r.data_quality.score)}/>
          <Metrics>
            <Metric label="Số phiên">{formatNumber(r.data_quality.n_rows)}</Metric>
            <Metric label="Phiên khóa trần / sàn">{r.data_quality.n_lock_ceiling} / {r.data_quality.n_lock_floor}</Metric>
          </Metrics>
          {[...r.data_quality.issues, ...r.data_quality.flags].length > 0 && <p className={styles.note}>{[...r.data_quality.issues, ...r.data_quality.flags].map(i => dqIssues[i] ?? i).join(" · ")}</p>}
          {r.data_quality.fail_reasons.length > 0 && <Notice tone="negative">{r.data_quality.fail_reasons.join(" · ")}</Notice>}
          {has(r.liquidity) && <Metrics>
            <Metric label="Hạng thanh khoản">{r.liquidity.tier}</Metric>
            <Metric label="GTGD 20 phiên">{formatVndCompact(r.liquidity.adv20_vnd)}</Metric>
            <Metric label="Giao dịch được" note={`${r.liquidity.traded_days_20}/20 phiên có giao dịch`}>{r.liquidity.tradable ? "Có" : "Không"}</Metric>
          </Metrics>}
          {has(r.costs) && <Metrics>
            <Metric label="Chi phí khứ hồi">{formatNumber(r.costs.roundtrip_bps, 0)} bps</Metric>
            <Metric label="Hòa vốn gộp">{formatPercent(r.costs.breakeven_gross_return, 2)}</Metric>
          </Metrics>}
          {r.liquidity.reasons && r.liquidity.reasons.length > 0 && <p className={styles.note}>{r.liquidity.reasons.join(" · ")}</p>}
        </Card>

        <Card id="vol" tone="model" icon={Gauge} title="Biến động GJR-GARCH">
          {has(r.volatility) && r.volatility.model ? <>
            <Metrics>
              <Metric label="Sigma phiên kế tiếp">{formatPercent(r.volatility.next_day_sigma, 2)}</Metric>
              <Metric label="Quy năm">{formatPercent(r.volatility.next_day_sigma_annualized, 1)}</Metric>
            </Metrics>
            <Meter label="Phân vị so với lịch sử ngoài mẫu" valueText={`${formatNumber(r.volatility.sigma_percentile_vs_oos_history, 0)}/100`} value={r.volatility.sigma_percentile_vs_oos_history} tone="model"/>
            <p className={styles.note}>Biến động hiện tại ở phân vị {formatNumber(r.volatility.sigma_percentile_vs_oos_history, 0)} so với {formatNumber(r.volatility.n_oos)} quan sát lịch sử của chính mã.</p>
            {r.volatility.warning && <p className={styles.note}>{r.volatility.warning}</p>}
          </> : unavailable(["volatility"], r)}
        </Card>
      </div>

      <Card id="regime" tone="info" icon={Waves} title="Chế độ thị trường (HMM)" action={rg.current_state ? <Badge tone={regimeTone[rg.current_state] ?? "info"}>{regimeNames[rg.current_state] ?? rg.current_state}</Badge> : undefined}>
        {has(rg) && rg.current_state ? <>
          {rg.fallback ? <Notice tone="warn">{regimeStatus[rg.status ?? ""] ?? "Dùng quy tắc thay cho mô hình HMM."}</Notice> : probs.length > 0 && <>
            <div className={styles.hmm} role="img" aria-label={`Xác suất theo trạng thái: ${probs.map(([k, v]) => `${regimeNames[k] ?? k} ${formatPercent(v, 1)}`).join(", ")}`}>{probs.map(([k, v]) => <i key={k} style={{ width: `${v * 100}%`, background: regimeColor[k] ?? "var(--info)" }}/>)}</div>
            <div className={styles.hmmLegend}>{probs.map(([k, v]) => <span key={k}><i style={{ background: regimeColor[k] ?? "var(--info)" }}/>{regimeNames[k] ?? k}<b>{formatPercent(v, 1)}</b></span>)}</div>
          </>}
          {rg.low_confidence && <p className={styles.note}>Độ tin cậy nhận diện trạng thái thấp.</p>}
          {has(r.market_regime) && <Metrics>
            <Metric label="VNINDEX"><Badge tone={regimeTone[r.market_regime.label ?? ""] ?? "info"}>{regimeNames[r.market_regime.label ?? ""] ?? r.market_regime.label}</Badge></Metric>
            <Metric label="Lợi suất 5 / 20 phiên">{formatPercent(r.market_regime.ret_5d, 2, true)} / {formatPercent(r.market_regime.ret_20d, 2, true)}</Metric>
          </Metrics>}
          {rg.state_stats && rg.state_stats.length > 0 && <TableWrap label="Thống kê theo trạng thái"><table className={kit.table}><thead><tr><th>Trạng thái</th><th>Chiếm tỷ lệ</th><th>Kéo dài (phiên)</th><th>Lợi suất TB/ngày</th><th>Độ lệch chuẩn</th></tr></thead><tbody>{rg.state_stats.map(s => <tr key={s.label}><td>{regimeNames[s.label] ?? s.label}</td><td>{formatPercent(s.occupancy, 1)}</td><td>{formatNumber(s.expected_duration_days, 1)}</td><td>{formatPercent(s.mean_return, 3)}</td><td>{formatPercent(s.return_std, 2)}</td></tr>)}</tbody></table></TableWrap>}
        </> : unavailable(["regime"], r)}
      </Card>

      <Card id="cone" tone="info" icon={LineChart} title="Nón giá và khoảng conformal">
        {r.forecast.cone && r.forecast.last_close != null ? <>
          <PriceCone lastClose={r.forecast.last_close} path={r.forecast.cone.path} conformal={conformal}/>
          <div className={styles.legend}><span><i style={{ background: "var(--accent)", height: 4 }}/>Trung vị (P50)</span><span><i className="dash"/>P5 và P95</span>{conformal.length > 0 && <span><i className="band"/>Khoảng conformal 90%</span>}<span>Rê chuột để xem giá theo từng phiên</span></div>
          <TableWrap label="Nón giá theo số phiên"><table className={kit.table}><thead><tr><th>Số phiên</th><th>P5</th><th>P50</th><th>P95</th><th>Conformal 90%</th></tr></thead><tbody>
            {Object.entries(r.forecast.cone.horizons).map(([h, v]) => { const c = r.forecast.conformal?.find(x => String(x.horizon) === h); return <tr key={h}><td>{h}</td><td>{formatPrice(v.p5)}</td><td>{formatPrice(v.p50)}</td><td>{formatPrice(v.p95)}</td><td>{c ? `${formatPrice(c.lower)} – ${formatPrice(c.upper)}` : "—"}</td></tr>; })}</tbody></table></TableWrap>
        </> : unavailable(["forecast", "volatility"], r)}
      </Card>

      <Card id="plan" tone="accent" icon={Target} title="Kế hoạch giao dịch">
        {has(r.risk_plan) && r.risk_plan.entry != null ? <>
          <div className={styles.grid2}>
            <Ladder plan={r.risk_plan}/>
            <div style={{ display: "grid", gap: 16, alignContent: "start" }}>
              <Metrics>
                <Metric label="Lãi / lỗ (R:R)">{formatNumber(r.risk_plan.reward_risk, 2)}</Metric>
                <Metric label="ATR">{formatPercent(r.risk_plan.atr_pct, 2)}</Metric>
                <Metric label="Khối lượng" note={r.risk_plan.sizing ? bindingCaps[r.risk_plan.sizing.binding_cap] ?? r.risk_plan.sizing.binding_cap : undefined}>{formatNumber(r.risk_plan.sizing?.shares)} cp</Metric>
                <Metric label="Giá trị vị thế" note={`Vốn tham chiếu ${formatVndCompact(r.risk_plan.account_size_vnd)}`}>{formatVndCompact(r.risk_plan.sizing?.value_vnd)}</Metric>
                <Metric label="Rủi ro tối đa" note={`${formatVnd(r.risk_plan.sizing?.risk_per_share)}/cp`}>{formatVndCompact(r.risk_plan.sizing?.risk_amount_vnd)}</Metric>
                <Metric label="Thanh toán · số phiên thoát">{r.risk_plan.settlement} · {r.risk_plan.exit_days}</Metric>
              </Metrics>
              {r.risk_plan.flags && r.risk_plan.flags.length > 0 && <p className={styles.note}>{r.risk_plan.flags.join(" · ")}</p>}
              {r.structure.support_resistance && <p className={styles.note}>Hỗ trợ gần nhất {formatPrice(r.structure.support_resistance.support?.price)} · Kháng cự gần nhất {formatPrice(r.structure.support_resistance.resistance?.price)} · Xu hướng dài hạn: {hurstNames[r.structure.hurst_regime ?? "UNKNOWN"] ?? r.structure.hurst_regime}</p>}
            </div>
          </div>
        </> : unavailable(["risk_plan"], r)}
      </Card>

      <Card id="prob" tone="cyan" icon={Percent} title="Xác suất tần suất thực nghiệm">
        {r.probability.by_horizon && r.probability.by_horizon.length > 0 ? <>
          <p className={styles.note}>Tần suất giá tăng sau N phiên trong lịch sử chính mã, kèm khoảng tin cậy Wilson 95%. Không phải xác suất dự báo.</p>
          <div>{r.probability.by_horizon.map(h => <div key={h.horizon} className={styles.probRow}><b>{h.horizon} phiên</b><div className={styles.probCells}>
            <div><b>{formatPercent(h.unconditional.p, 0)}</b><Interval lo={h.unconditional.ci95[0]} hi={h.unconditional.ci95[1]} p={h.unconditional.p}/><small>Mọi điểm: {h.unconditional.k}/{h.unconditional.n} · Wilson {formatPercent(h.unconditional.ci95[0], 0)}–{formatPercent(h.unconditional.ci95[1], 0)}</small></div>
            <div>{h.current_setup_known && h.similar.status === "ok" ? <><b>{formatPercent(h.similar.p, 0)}</b><Interval lo={h.similar.ci95[0]} hi={h.similar.ci95[1]} p={h.similar.p}/><small>Setup tương tự: {h.similar.k}/{h.similar.n} · Wilson {formatPercent(h.similar.ci95[0], 0)}–{formatPercent(h.similar.ci95[1], 0)}</small></> : <small>Chưa xác định được setup hiện tại hoặc chưa đủ mẫu tương tự.</small>}</div>
          </div></div>)}</div>
        </> : unavailable(["probability"], r)}
      </Card>

      <Card id="score" tone="positive" icon={ListChecks} title="Điểm và nhãn">
        {sc.score != null && sc.factors_unit ? <>
          <div className={styles.grid2}>
            <div style={{ display: "grid", gap: 12, alignContent: "start" }}>{Object.entries(sc.factors_unit).map(([k, v]) => <Meter key={k} size="sm" label={scoreFactorNames[k] ?? k} valueText={formatNumber(v * 100, 0)} value={v * 100} tone={bandTone(v * 100)}/>)}</div>
            <div style={{ display: "grid", gap: 14, alignContent: "start" }}>
              <Metrics>
                <Metric label="Điểm">{formatNumber(sc.score, 1)}</Metric>
                <Metric label="Điểm thô × hệ số chế độ">{formatNumber(sc.raw_score, 1)} × {formatNumber(sc.regime_multiplier, 2)}</Metric>
              </Metrics>
              <Badge tone={sc.score_kind === "validated" ? "positive" : "neutral"}>{sc.score_kind === "validated" ? "Điểm đã qua kiểm định" : "Điểm mô tả, chưa qua kiểm định"}</Badge>
              {sc.validation && <p className={styles.note}>Kiểm định điểm của chính mã: {sc.validation.passed ? "đạt" : "chưa đạt"}{sc.validation.n ? ` · ${sc.validation.n} quan sát, ${sc.validation.n_folds} fold` : ""}.{sc.validation.reasons?.length ? ` ${sc.validation.reasons.map(reasonText).join("; ")}.` : ""}</p>}
            </div>
          </div>
        </> : unavailable(["scoring"], r)}
        <p className={styles.note}>Nhãn hành động trung tính; không phải khuyến nghị mua hay bán.</p>
      </Card>

      <section id="tech"><Collapsible title="Chi tiết kỹ thuật">
        <Collapsible title="Mô hình biến động GARCH">{r.volatility.model ? <Metrics>
          <Metric label="Mô hình">{r.volatility.model.kind === "gjr_garch_t" ? "GJR-GARCH(1,1) Student-t" : r.volatility.model.kind}</Metric>
          <Metric label="Persistence">{formatNumber(r.volatility.model.persistence, 3)}</Metric>
          <Metric label="α / β / γ">{formatNumber(r.volatility.model.alpha, 3)} / {formatNumber(r.volatility.model.beta, 3)} / {formatNumber(r.volatility.model.gamma, 3)}</Metric>
          <Metric label="Bậc tự do ν">{formatNumber(r.volatility.model.nu, 1)}</Metric>
          <Metric label="Lần fit lại" note={`${r.volatility.n_fallback_ewma} lần dùng EWMA thay thế`}>{r.volatility.n_refits}</Metric>
        </Metrics> : <p className={styles.empty}>Chưa có.</p>}</Collapsible>
        <Collapsible title="Kiểm định VaR">{r.backtests.var && r.backtests.var.length > 0 ? <TableWrap label="Kiểm định VaR"><table className={kit.table}><thead><tr><th>Mức VaR</th><th>Số quan sát</th><th>Vượt VaR (kỳ vọng)</th><th>Tỷ lệ vượt</th><th>Kupiec p</th><th>Độc lập p</th><th>Có điều kiện p</th><th>Basel</th><th>Kết quả</th></tr></thead><tbody>
          {r.backtests.var.map(v => <tr key={v.level}><td>{formatPercent(v.level, 0)}</td><td>{v.n}</td><td>{v.exceedances} ({formatNumber(v.expected, 1)})</td><td>{formatPercent(v.rate, 2)}</td><td>{formatNumber(v.kupiec_p, 3)}</td><td>{formatNumber(v.independence_p, 3)}</td><td>{formatNumber(v.cc_p, 3)}</td><td>{basel[v.basel_zone] ?? v.basel_zone}</td><td>{pass(v.status === "pass", "Đạt", "Không đạt")}</td></tr>)}</tbody></table></TableWrap>
          : <p className={styles.empty}>Chưa chạy được kiểm định VaR.</p>}</Collapsible>
        <Collapsible title="Độ phủ conformal">{r.backtests.conformal_coverage && r.backtests.conformal_coverage.length > 0 ? <TableWrap label="Độ phủ conformal"><table className={kit.table}><thead><tr><th>Số phiên</th><th>Độ phủ thực</th><th>Danh nghĩa</th><th>Khoảng tin cậy</th><th>Số mẫu</th><th>Kết quả</th></tr></thead><tbody>
          {r.backtests.conformal_coverage.map(c => <tr key={c.horizon}><td>{c.horizon}</td><td>{formatPercent(c.coverage, 1)}</td><td>{formatPercent(c.nominal, 0)}</td><td>{formatPercent(c.ci[0], 1)} – {formatPercent(c.ci[1], 1)}</td><td>{c.n_test}</td><td>{pass(c.within_tolerance, "Trong dung sai", "Lệch")}</td></tr>)}</tbody></table></TableWrap> : <p className={styles.empty}>Chưa có.</p>}</Collapsible>
        {r.forecast.arima_test && <p className={styles.note}>Mô hình ARIMA {r.forecast.arima_test.beats_random_walk ? "tốt hơn" : "không tốt hơn"} bước ngẫu nhiên (Diebold-Mariano {formatNumber(r.forecast.arima_test.dm_stat, 2)}, p = {formatNumber(r.forecast.arima_test.p_value, 3)}, n = {r.forecast.arima_test.n_eval}).</p>}
        {r.probability.calibration && <p className={styles.note}>Hiệu chỉnh xác suất: {r.probability.calibration.status === "ok" ? `Brier ${formatNumber(r.probability.calibration.brier, 3)}, ECE ${formatNumber(r.probability.calibration.ece, 3)}; ${r.probability.calibration.passes_gate ? "đạt" : "chưa đạt"} cổng hiệu chỉnh (${r.probability.calibration.n} quan sát).` : "chưa đủ dữ liệu để kiểm định."}</p>}
        {Object.keys(r.component_errors).length > 0 && <ul className={styles.errors}>{Object.entries(r.component_errors).map(([name, msg]) => <li key={name}><b>{name}</b> <span>{msg.startsWith("DEPENDENCY_FAILED:") ? `Phụ thuộc vào thành phần lỗi: ${msg.slice("DEPENDENCY_FAILED:".length).split(",").join(", ")}` : msg}</span></li>)}</ul>}
      </Collapsible></section>
      <ModelDisclaimer kind="quant"/>
    </div>
  </div>;
}
