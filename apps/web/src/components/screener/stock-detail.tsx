"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { formatDate, formatNumber, formatPrice, formatVndCompact } from "@/lib/api/format";
import type { CriterionGroup, ScreeningDetail } from "@/lib/api/types";
import { assessmentAll, criterionNames, criterionReasons, factorNames, groupLabels, labelDetailReasons, labelExplain, labelNames, rejectionLabels, stateLabels, tierLabels } from "@/content/engine-labels";
import { ErrorNotice } from "../account/common";
import { Modal } from "../ui";
import styles from "../screener.module.css";
import { TierBadge } from "./screener";
import { change, price, volume } from "./format";

const groups: CriterionGroup[] = ["strong", "accumulation", "distribution"];
const detailCache = new Map<string, ScreeningDetail>();

function FactorBars({ z, used }: { z: Partial<Record<string, number | null>>; used: Record<string, number | undefined> }) {
  const names = Object.keys(factorNames);
  const span = 3;
  return <div>{names.map(name => {
    const value = z[name];
    const clamped = value == null ? 0 : Math.max(-span, Math.min(span, value));
    const w = (Math.abs(clamped) / span) * 50;
    return <div key={name} className={styles.zRow}>
      <span>{factorNames[name]}{used[name] ? <small style={{ color: "var(--accent)" }}> · trong điểm tổng hợp ({used[name]! > 0 ? "+" : "−"})</small> : null}</span>
      <svg viewBox="0 0 100 14" preserveAspectRatio="none" role="img" aria-label={`${factorNames[name]}: ${value == null ? "thiếu dữ liệu" : formatNumber(value, 2)}`}>
        <line x1="50" x2="50" y1="0" y2="14" stroke="var(--border)"/>
        {value != null && <rect x={clamped >= 0 ? 50 : 50 - w} y="3" width={w} height="8" fill={clamped >= 0 ? "var(--positive)" : "var(--negative)"}/>}
      </svg>
      <span>{value == null ? "—" : formatNumber(value, 2)}</span>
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
  return <Modal title={`${symbol} · Chi tiết screening`} onClose={onClose} className={styles.dialog}>
    <div className={styles.detailBody}>
      {error ? <><ErrorNotice error={error}/><button className={styles.button} onClick={() => setRetry(x => x + 1)}>Thử lại</button></> : !r || !run ? <p role="status">Đang tải đánh giá chi tiết…</p> : <>
        <div className={styles.heading}><div>
          <p>{r.exchange}{r.sector ? ` · ${r.sector}` : ""} · Phiên quét {formatDate(run.session)}{p?.bar_date && p.bar_date !== run.session ? ` · Giá ngày ${formatDate(p.bar_date)}` : ""}</p>
          <h3>{p ? `${formatPrice(p.close)} ₫` : "—"} <span className={(p?.pct_change_1d ?? 0) < 0 ? styles.negative : styles.positive}>{change(p?.pct_change_1d)}</span></h3>
          <p>{data.ranks.overall ? `Hạng ${data.ranks.overall} xếp hạng` : "Ngoài bảng xếp hạng"}{data.ranks.distribution ? ` · Hạng ${data.ranks.distribution} nhóm cần thận trọng` : ""} · GTGD 20 phiên {formatVndCompact(v?.adv20_value_vnd)}</p>
        </div><span className={styles.status}>{r.status === "REJECTED" ? "Bị loại" : r.status === "SCORED" ? "Đã chấm điểm, chưa xếp hạng" : "Đã xếp hạng"}</span></div>
        <section className={styles.detailSection}><h3>Mức bằng chứng</h3>
          <p><TierBadge tier={r.tier}/> {tierLabels[r.tier]?.note}</p>
          <dl className={styles.metrics}>
            <div className={styles.metric}><dt>Điểm tổng hợp (z so chéo)</dt><dd>{formatNumber(r.composite, 2)}</dd></div>
            <div className={styles.metric}><dt>Điểm tiêu chí (0-100)</dt><dd>{formatNumber(r.overall_score, 1)}</dd></div>
            <div className={styles.metric}><dt>Đánh giá mô tả</dt><dd>{r.assessment ? assessmentAll[r.assessment] ?? r.assessment : "—"}</dd></div>
            <div className={styles.metric}><dt>Thanh khoản tối thiểu</dt><dd>{r.hard_pass ? "Đạt" : "Không đạt"}</dd></div>
          </dl></section>
        <section className={styles.detailSection}><h3>Nhãn</h3>
          {r.label ? <p><span className={styles.chip} data-kind={r.label === "HIDDEN_GEM" ? "gem" : undefined}>{labelNames[r.label]}</span> {labelExplain[r.label]}</p> : <p>Chưa đạt nhãn Khỏe hay Hidden gem.</p>}
          {!r.label && detail && <><p>Chưa đạt Khỏe: {detail.failed_khoe?.length ? detail.failed_khoe.map(c => labelDetailReasons[c] ?? c).join(" · ") : "—"}.</p><p>Chưa đạt Hidden gem: {detail.failed_gem?.length ? detail.failed_gem.map(c => labelDetailReasons[c] ?? c).join(" · ") : "—"}.</p></>}
          {detail?.unavailable?.length ? <p>Thiếu dữ liệu: {detail.unavailable.map(c => labelDetailReasons[c] ?? c).join(" · ")}.</p> : null}
          {detail?.strength_score != null && <p>Điểm sức mạnh trong nhóm so sánh: {formatNumber(detail.strength_score, 0)}/100.</p>}</section>
        {r.rejection_reasons.length > 0 && <section className={styles.detailSection}><h3>Lý do loại</h3><div className={styles.reasons}>{r.rejection_reasons.map(code => <span key={code} className={styles.tier}>{rejectionLabels[code] ?? code}</span>)}</div></section>}
        <div className={styles.groupCards}>{groups.map(g => { const s = r.groups[g]; return <section key={g}><h3>{groupLabels[g]}</h3>
          <strong className={g === "distribution" && (s?.score ?? 0) >= 50 ? styles.negative : undefined}>{s?.score == null ? "—" : `${formatNumber(s.score, 0)}%`}</strong>
          <small className={styles.groupMeta}>{s ? `${s.true_count} đạt · ${s.false_count} không · ${s.unavailable_count} thiếu dữ liệu` : "Chưa có dữ liệu"}</small></section>; })}</div>
        {groups.map(g => <section key={g} className={styles.detailSection}><h3>Tiêu chí nhóm {groupLabels[g]}</h3>
          <ul className={styles.criteria}>{Object.entries(r.criteria).filter(([, c]) => c.group === g).map(([id, c]) => <li key={id}><span>{criterionNames[id] ?? id}</span><span className={styles.state} data-state={c.state}>{stateLabels[c.state]}</span>{c.reason && <small>{criterionReasons[c.reason] ?? c.reason}</small>}</li>)}</ul></section>)}
        <section className={styles.detailSection}><h3>Factor so chéo toàn sàn (z)</h3><FactorBars z={r.factor_z} used={run.composite_factors}/></section>
      </>}
      <div className={styles.actions}><Link className={styles.primary} href={`/analysis?symbol=${encodeURIComponent(symbol)}${session ? `&target_session=${encodeURIComponent(session)}` : ""}`}>Phân tích Quant ↗</Link></div>
    </div>
  </Modal>;
}
