"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { formatDate, formatNumber, formatPrice, formatVndCompact } from "@/lib/api/format";
import type { CriterionGroup, ScreeningDetail } from "@/lib/api/types";
import { assessmentAll, criterionNames, criterionReasons, factorNames, groupLabels, labelDetailReasons, labelExplain, labelNames, rejectionLabels, stateLabels } from "@/content/engine-labels";
import { ErrorNotice } from "../account/common";
import { Modal } from "../ui";
import { Arrow, Badge, Meter, Notice, Tip, bandTone, kit } from "../kit/kit";
import styles from "../screener.module.css";
import { TierBadge } from "./screener";
import { assessmentTone, price, volume } from "./format";

const groups: CriterionGroup[] = ["strong", "accumulation", "distribution"];
const groupTone = { strong: "positive", accumulation: "info", distribution: "negative" } as const;
const detailCache = new Map<string, ScreeningDetail>();

function FactorBars({ z, used }: { z: Partial<Record<string, number | null>>; used: Record<string, number | undefined> }) {
  const span = 3;
  return <div>{Object.keys(factorNames).map(name => {
    const value = z[name];
    const clamped = value == null ? 0 : Math.max(-span, Math.min(span, value));
    const w = (Math.abs(clamped) / span) * 50;
    return <div key={name} className={styles.z}>
      <span>{factorNames[name]}{used[name] ? <span className={styles.used}> · trong điểm tổng hợp ({used[name]! > 0 ? "+" : "−"})</span> : null}</span>
      <svg viewBox="0 0 100 16" preserveAspectRatio="none" role="img" aria-label={`${factorNames[name]}: ${value == null ? "thiếu dữ liệu" : formatNumber(value, 2)}`}>
        <rect x="0" y="5" width="100" height="6" rx="3" fill="var(--overlay)"/><line x1="50" x2="50" y1="0" y2="16" stroke="var(--border-strong)"/>
        {value != null && <rect x={clamped >= 0 ? 50 : 50 - w} y="4" width={w} height="8" rx="2" fill={clamped >= 0 ? "var(--positive)" : "var(--negative)"}/>}
      </svg>
      <span className={styles.zv + " zv"}>{value == null ? "—" : formatNumber(value, 2)}</span>
    </div>;
  })}</div>;
}

export function StockDetail({ runId, symbol, session, onClose }: { runId: string; symbol: string; session?: string; onClose: () => void }) {
  const key = `${runId}:${symbol}`;
  const [data, setData] = useState<ScreeningDetail | undefined>(() => detailCache.get(key));
  const [error, setError] = useState<Error>(), [retry, setRetry] = useState(0);
  useEffect(() => {
    if (detailCache.has(key)) return;
    const controller = new AbortController();
    setError(undefined);
    // Mỗi lần đọc chi tiết tính một lượt xem; mở lại từ bộ nhớ.
    api.screeningSymbol(runId, symbol, controller.signal).then(next => { detailCache.set(key, next); setData(next); }).catch(err => { if (!controller.signal.aborted) setError(err); });
    return () => controller.abort();
  }, [key, runId, symbol, retry]);
  const r = data?.result, run = data?.run;
  const p = r && price(r as never), v = r && volume(r as never);
  const detail = r?.label_detail;
  return <Modal title={`Chi tiết screening · ${symbol}`} onClose={onClose}>
    {error ? <div className={styles.body}><ErrorNotice error={error}/><button className={kit.btn} onClick={() => setRetry(x => x + 1)}>Thử lại</button></div> : !r || !run ? <div className={styles.body}><p role="status">Đang tải đánh giá chi tiết…</p></div> : <>
      <div className={styles.hero}>
        <div>
          <h3>{symbol}</h3>
          <div className={styles.heroPrice}><span>{p ? `${formatPrice(p.close)} ₫` : "—"}</span><Arrow value={p?.pct_change_1d}/></div>
          <p className={styles.heroMeta}>{r.exchange}{r.sector ? ` · ${r.sector}` : ""} · Phiên quét {formatDate(run.session)}{p?.bar_date && p.bar_date !== run.session ? ` · Giá ngày ${formatDate(p.bar_date)}` : ""} · GTGD 20 phiên {formatVndCompact(v?.adv20_value_vnd)}</p>
          <div className={styles.chips} style={{ marginTop: 12 }}>
            <TierBadge tier={r.tier}/>
            {r.assessment && <Badge tone={assessmentTone[r.assessment] ?? "neutral"}>{assessmentAll[r.assessment] ?? r.assessment}</Badge>}
            {r.label && <Tip text={labelExplain[r.label]}><Badge tone={r.label === "HIDDEN_GEM" ? "model" : "positive"}>{labelNames[r.label]}</Badge></Tip>}
            <Badge tone="neutral">{r.status === "REJECTED" ? "Bị loại" : r.status === "SCORED" ? "Đã chấm điểm, chưa xếp hạng" : "Đã xếp hạng"}</Badge>
          </div>
        </div>
        <div style={{ textAlign: "right" }}>
          <div className={kit.muted} style={{ fontSize: 13 }}>Điểm tiêu chí</div>
          <div style={{ font: "600 40px/1.1 var(--font-mono)", color: "var(--accent)" }}>{formatNumber(r.overall_score, 1)}</div>
          <div className={kit.muted} style={{ fontSize: 13 }}>Tổng hợp z {formatNumber(r.composite, 2)} · {data.ranks.overall ? `hạng ${data.ranks.overall}` : "ngoài bảng xếp hạng"}{data.ranks.distribution ? ` · phân phối hạng ${data.ranks.distribution}` : ""}</div>
        </div>
      </div>
      <div className={styles.body}>
        <Notice tone="info">Sàng lọc mô tả trạng thái giá và khối lượng; điểm và nhãn không phải dự báo. Thanh khoản tối thiểu: <b>{r.hard_pass ? "đạt" : "không đạt"}</b>.</Notice>
        {r.rejection_reasons.length > 0 && <Notice tone="warn"><b>Lý do loại:</b> {r.rejection_reasons.map(code => rejectionLabels[code] ?? code).join(" · ")}</Notice>}
        <div className={styles.cols3}>{groups.map(g => { const s = r.groups[g]; return <div key={g} className={styles.grp}><h4>{groupLabels[g]}</h4>
          <strong>{s?.score == null ? "—" : `${formatNumber(s.score, 0)}%`}</strong>
          <Meter value={s?.score} tone={groupTone[g]}/>
          <small>{s ? `${s.true_count} đạt · ${s.false_count} không · ${s.unavailable_count} thiếu dữ liệu` : "Chưa có dữ liệu"}</small></div>; })}</div>
        <div>
          <h3 className={styles.sectionTitle}>Tiêu chí (21)</h3>
          <div className={styles.legend} style={{ marginBottom: 12 }}><Badge tone="positive">Đạt</Badge><Badge tone="neutral">Không đạt</Badge><Badge tone="warn">Thiếu dữ liệu</Badge></div>
          {groups.map(g => <div key={g} style={{ marginBottom: 14 }}><h4 className={kit.muted} style={{ margin: "0 0 8px", fontSize: 13 }}>{groupLabels[g]}</h4>
            <div className={styles.crit}>{Object.entries(r.criteria).filter(([, c]) => c.group === g).map(([id, c]) => <Tip key={id} low text={`${stateLabels[c.state]}${c.reason ? `: ${criterionReasons[c.reason] ?? c.reason}` : ""}`}><span className={styles.chip} data-state={c.state}>{criterionNames[id] ?? id}</span></Tip>)}</div></div>)}
        </div>
        <div>
          <h3 className={styles.sectionTitle}>Nhãn</h3>
          {r.label ? <Notice tone="positive">{labelExplain[r.label]}</Notice> : <Notice tone="info">Chưa đạt nhãn Khỏe hay Hidden gem.{detail?.failed_khoe?.length ? <> Khỏe còn thiếu: {detail.failed_khoe.map(c => labelDetailReasons[c] ?? c).join(", ")}.</> : null}{detail?.failed_gem?.length ? <> Hidden gem còn thiếu: {detail.failed_gem.map(c => labelDetailReasons[c] ?? c).join(", ")}.</> : null}</Notice>}
          {detail?.unavailable?.length ? <p className={kit.muted} style={{ fontSize: 13 }}>Thiếu dữ liệu: {detail.unavailable.map(c => labelDetailReasons[c] ?? c).join(" · ")}.</p> : null}
          {detail?.strength_score != null && <Meter label="Điểm sức mạnh trong nhóm so sánh" valueText={`${formatNumber(detail.strength_score, 0)}/100`} value={detail.strength_score} tone={bandTone(detail.strength_score)}/>}
        </div>
        <div><h3 className={styles.sectionTitle}>Yếu tố so chéo toàn sàn (z)</h3><FactorBars z={r.factor_z} used={run.composite_factors}/></div>
      </div>
    </>}
    <div className={styles.body} style={{ paddingTop: 0, justifyItems: "end" }}><Link className={kit.btnPrimary} href={`/analysis?symbol=${encodeURIComponent(symbol)}${session ? `&target_session=${encodeURIComponent(session)}` : ""}`}>Phân tích Quant ↗</Link></div>
  </Modal>;
}
