"use client";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { formatDate, formatDateTime } from "@/lib/api/format";
import type { BoardRow, ScreeningBoard, ScreeningGroup, SlotFilter } from "@/lib/api/types";
import { assessmentAll, factorNames, groupLabels, labelNames, rejectionLabels, slotInput, slotLabels, tierLabels } from "@/content/engine-labels";
import { Guard } from "../account/session";
import { ErrorNotice } from "../account/common";
import { PageHeading } from "../ui";
import { ModelDisclaimer } from "../model-disclaimer";
import styles from "../screener.module.css";
import { StockDetail } from "./stock-detail";
import { change, formatNumber, formatPrice, formatVndCompact, pctScore, price, volume } from "./format";

const slotButtons: { value: SlotFilter; label: string }[] = [{ value: "ALL", label: "Mới nhất" }, { value: "AM", label: "Ca sáng (AM)" }, { value: "PM", label: "Ca chiều (PM)" }];
const PAGE = 10;

export function Screener() {
  return <><PageHeading title="Quét toàn sàn" description="Xếp hạng và nhóm cần thận trọng theo từng ca quét, kèm mức bằng chứng kiểm định của danh sách."/><Guard><ScreeningExperience/></Guard></>;
}
export function TierBadge({ tier }: { tier: string }) {
  return <span className={styles.tier} data-tier={tier} title={tierLabels[tier]?.note}>{tierLabels[tier]?.name ?? tier}</span>;
}
function ScreeningExperience() {
  const [slot, setSlot] = useState<SlotFilter>("ALL");
  const [version, setVersion] = useState(0);
  const [board, setBoard] = useState<ScreeningBoard>();
  const [error, setError] = useState<Error>(), [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<{ runId: string; slot: SlotFilter; symbol: string }>();
  const shown = useRef<string>(undefined);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    void (async () => {
      const latest = await api.screeningLatest(slot, controller.signal);
      // Cùng run đang hiển thị: không đọc lại bảng (mỗi lần đọc bảng tính một lượt xem).
      if (shown.current === `${slot}:${latest.run_id}`) return;
      const next = await api.screeningBoard(latest.run_id, slot, controller.signal);
      shown.current = `${slot}:${latest.run_id}`;
      setBoard(next); setError(undefined);
    })().catch(err => {
      if (controller.signal.aborted) return;
      setError(err);
      if (err instanceof ApiError && err.code !== "SCREENING_QUOTA_EXCEEDED" && err.status !== 0 && err.status < 500) { setBoard(undefined); shown.current = undefined; }
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [slot, version]);
  useEffect(() => {
    if (error instanceof ApiError && error.code === "SCREENING_QUOTA_EXCEEDED") return;
    const timer = setInterval(() => { if (document.visibilityState === "visible") setVersion(v => v + 1); }, 60000);
    return () => clearInterval(timer);
  }, [error]);
  const quotaOut = error instanceof ApiError && error.code === "SCREENING_QUOTA_EXCEEDED";
  const notReady = error instanceof ApiError && (error.status === 404 || error.code.includes("NOT_READY"));
  const run = board?.run;
  const stale = !!run && !!run.data_session && run.data_session < run.session;
  const open = useCallback((row: BoardRow) => board && setSelected({ runId: board.run.run_id, slot, symbol: row.symbol }), [board, slot]);
  return <div className={styles.board} tabIndex={-1} aria-label="Kết quả quét toàn sàn">
    <div className={styles.toolbar}>
      <div className={styles.slots} role="group" aria-label="Chọn ca quét">{slotButtons.map(b => <button key={b.value} aria-pressed={slot === b.value} onClick={() => { shown.current = undefined; setSlot(b.value); }}>{b.label}</button>)}</div>
      <button className={styles.button} onClick={() => { shown.current = undefined; setVersion(v => v + 1); }} disabled={loading}>{loading ? "Đang cập nhật…" : "Kiểm tra bản mới ↻"}</button>
    </div>
    {quotaOut && !board && <section className={styles.empty} role="status"><h2>Đã dùng hết lượt xem quét hôm nay</h2><p>Hạn mức đặt lại lúc 00:00 giờ Việt Nam. Nâng gói để có thêm lượt xem.</p><Link href="/plans">Xem các gói phân tích</Link></section>}
    {!board && !quotaOut && notReady && <section className={styles.empty} role="status"><h2>Chưa có kết quả được công bố</h2><p>Kết quả sẽ xuất hiện tại đây khi ca quét hoàn tất.</p></section>}
    {!board && !quotaOut && !notReady && error && <><ErrorNotice error={error}/><button className={styles.button} onClick={() => setVersion(v => v + 1)}>Thử lại</button></>}
    {!board && !error && <div className={styles.skeleton} role="status" aria-label="Đang tải kết quả quét"/>}
    {board && run && <>
      <div className={styles.heading}><div>
        <span className={styles.tag}><i/> {slotLabels[run.slot] ?? run.slot}</span>
        <h2>Xếp hạng · <em>cần thận trọng</em></h2>
        <p>Phiên {formatDate(run.session)} · Dữ liệu giá ngày {formatDate(run.data_session)} · Công bố {formatDateTime(run.generated_at)} (giờ Việt Nam) · {board.quota.limit == null ? "Không giới hạn lượt xem" : `Còn ${board.quota.remaining}/${board.quota.limit} lượt xem hôm nay`}</p>
      </div><TierBadge tier={run.composite_tier}/></div>
      <p className={styles.tierNote}><b>{tierLabels[run.composite_tier]?.name}:</b> {tierLabels[run.composite_tier]?.note} {slotInput[run.input_kind]}</p>
      <p className={styles.factorLine} aria-label="Yếu tố trong điểm tổng hợp">Điểm tổng hợp gồm: {Object.entries(run.composite_factors).map(([name, sign]) => <span key={name}><b>{factorNames[name] ?? name}</b> ({(sign ?? 0) > 0 ? "+" : "−"})</span>)}</p>
      {quotaOut && <p role="status" className={styles.notice}>Đã dùng hết lượt xem quét hôm nay. Đang giữ kết quả đã tải; hạn mức đặt lại lúc 00:00 giờ Việt Nam. <Link href="/plans" style={{ color: "var(--accent)", textDecoration: "underline" }}>Xem các gói</Link></p>}
      {!quotaOut && (stale || error) && <p role="status" className={styles.notice}>Đang hiển thị kết quả gần nhất. {stale ? `Giá của ca này thuộc phiên ${formatDate(run.data_session)}, trễ so với phiên quét ${formatDate(run.session)}. ` : ""}{error ? "Chưa cập nhật được bản mới; sẽ tự thử lại." : ""}</p>}
      <BoardTable kind="opportunity" group="OVERALL" title="Xếp hạng cao nhất" description="Thứ tự theo điểm tổng hợp so chéo toàn sàn. Thứ hạng cao không phải cam kết tăng giá." rows={board.groups.OVERALL} loading={loading} onSelect={open} session={run.session}/>
      <BoardTable kind="caution" group="DISTRIBUTION" title="Cần thận trọng" description="Mã có điểm nhóm PHÂN PHỐI cao nhất: dấu hiệu áp lực bán, không phải danh sách mã kém chất lượng nhất." rows={board.groups.DISTRIBUTION} loading={loading} onSelect={open} session={run.session}/>
      {board.excluded.length > 0 && <details className={styles.excluded}><summary>{board.excluded.length} mã bị loại hoặc chưa đủ điều kiện xếp hạng{Object.keys(run.rejection_summary).length ? ` · ${Object.entries(run.rejection_summary).map(([k, v]) => `${rejectionLabels[k] ?? k}: ${v}`).join(" · ")}` : ""}</summary>
        <div style={{ overflowX: "auto" }}><table><thead><tr><th>Mã</th><th>Sàn</th><th>Ngành</th><th>Lý do loại</th></tr></thead><tbody>{board.excluded.map(row => <tr key={row.symbol}><td>{row.symbol}</td><td>{row.exchange}</td><td>{row.sector ?? "—"}</td><td>{row.rejection_reasons.map(r => rejectionLabels[r] ?? r).join(" · ") || "—"}</td></tr>)}</tbody></table></div></details>}
      <ModelDisclaimer kind="screening"/>
    </>}
    {selected && <StockDetail key={`${selected.runId}:${selected.symbol}`} runId={selected.runId} symbol={selected.symbol} session={board?.run.session} onClose={() => setSelected(undefined)}/>}
  </div>;
}
function Change({ value }: { value: number | null | undefined }) {
  return <span className={value == null || value === 0 ? undefined : value < 0 ? styles.negative : styles.positive}>{change(value)}</span>;
}
function BoardTable({ kind, group, title, description, rows, loading, onSelect, session }: { kind: "opportunity" | "caution"; group: ScreeningGroup; title: string; description: string; rows: BoardRow[]; loading: boolean; onSelect: (row: BoardRow) => void; session: string }) {
  const [shownCount, setShownCount] = useState(PAGE);
  const visible = rows.slice(0, shownCount);
  return <section className={`${styles.tableSection} ${kind === "caution" ? styles.caution : styles.opportunity}`} aria-busy={loading}>
    <div className={styles.heading}><div><h3>{title}</h3><p>{description}</p></div><span className={styles.rowCount}><b>{rows.length}</b> mã</span></div>
    <div className={styles.tableFrame}><div className={`${styles.scroll} ${styles.sheetScroll}`} tabIndex={0} role="region" aria-label={`${title}; cuộn ngang để xem`}>
      <table className={`${styles.table} ${styles.sheet}`} style={{ tableLayout: "auto" }}>
        <caption className={styles.srOnly}>{title}. Giá VND, GTGD trung bình 20 phiên.</caption>
        <thead><tr className={styles.columnRow}>
          <th scope="col">Mã</th><th scope="col">Sàn · Ngành</th><th scope="col">Điểm tổng hợp<span className={styles.unitNote}>z so chéo</span></th><th scope="col">Điểm tiêu chí<span className={styles.unitNote}>0-100</span></th><th scope="col">Đánh giá</th><th scope="col">Nhãn</th><th scope="col">Mức bằng chứng</th>
          <th scope="col">{groupLabels.strong}</th><th scope="col">{groupLabels.accumulation}</th><th scope="col">{groupLabels.distribution}</th><th scope="col">Giá<span className={styles.unitNote}>VND</span></th><th scope="col">% 1 phiên</th><th scope="col">GTGD 20 phiên</th>
        </tr></thead>
        <tbody>{visible.map(row => { const p = price(row), v = volume(row); return <tr key={row.symbol}>
          <th scope="row"><div className={styles.symbolLine}><small>{String(row.rank).padStart(2, "0")}</small><button className={styles.symbol} onClick={() => onSelect(row)}>{row.symbol}</button><Link className={styles.quantAction} href={`/analysis?symbol=${encodeURIComponent(row.symbol)}&target_session=${encodeURIComponent(session)}`} aria-label={`Phân tích Quant ${row.symbol}`} title="Phân tích Quant chi tiết"><ArrowUpRight size={13}/></Link></div></th>
          <td className={styles.textCell}>{row.exchange}<span className={styles.companyName}>{row.sector ?? ""}</span></td>
          <td>{formatNumber(row.composite, 2)}</td><td className={styles.quantScore}>{formatNumber(row.overall_score, 1)}</td>
          <td className={styles.textCell}>{row.assessment ? assessmentAll[row.assessment] ?? row.assessment : "—"}</td>
          <td className={styles.textCell}>{row.label ? <span className={styles.chip} data-kind={row.label === "HIDDEN_GEM" ? "gem" : undefined}>{labelNames[row.label]}</span> : <span className={styles.missing}>—</span>}</td>
          <td className={styles.textCell}><TierBadge tier={row.tier}/></td>
          <td>{pctScore(row.group_scores.strong)}</td><td>{pctScore(row.group_scores.accumulation)}</td><td className={(row.group_scores.distribution ?? 0) >= 50 ? styles.negative : undefined}>{pctScore(row.group_scores.distribution)}</td>
          <td>{formatPrice(p?.close)}</td><td><Change value={p?.pct_change_1d}/></td><td>{formatVndCompact(v?.adv20_value_vnd)}</td>
        </tr>; })}</tbody>
      </table>
      {!rows.length && <p role="status" className={styles.empty}>Chưa có mã phù hợp trong nhóm này.</p>}
    </div></div>
    {rows.length > shownCount && <button className={`${styles.button} ${styles.more}`} onClick={() => setShownCount(c => c + PAGE * 4)}>Hiện thêm ({rows.length - shownCount} mã)</button>}
    <div className={styles.sheetFooter}><span>{group === "OVERALL" ? "Chọn mã để xem chi tiết tiêu chí và factor" : "Điểm nhóm PHÂN PHỐI cao là dấu hiệu cần thận trọng"} · Cuộn ngang để xem toàn bộ <span aria-hidden="true">↔</span></span></div>
  </section>;
}
