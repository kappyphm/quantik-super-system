"use client";
import Link from "next/link";
import { ArrowUpRight, Ban, FlaskConical, Layers, RefreshCw, ShieldAlert, TrendingUp, ListOrdered } from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { formatDate, formatDateTime } from "@/lib/api/format";
import type { BoardRow, ScreeningBoard, SlotFilter } from "@/lib/api/types";
import { assessmentAll, factorNames, groupLabels, labelNames, rejectionLabels, slotInput, slotLabels, tierLabels } from "@/content/engine-labels";
import { Guard } from "../account/session";
import { ErrorNotice } from "../account/common";
import { PageHeading } from "../ui";
import { ModelDisclaimer } from "../model-disclaimer";
import { Arrow, Badge, Card, Collapsible, Meter, Notice, Segmented, StatCard, TableWrap, Tip, bandTone, kit } from "../kit/kit";
import styles from "../screener.module.css";
import { StockDetail } from "./stock-detail";
import { getShown, saveAnchor, setShown, slotFromUrl, slotToUrl, takeAnchor } from "./view-state";
import { assessmentTone, formatNumber, formatPrice, formatVndCompact, price, tierTone, volume } from "./format";

const slotButtons: { value: SlotFilter; label: string }[] = [{ value: "ALL", label: "Mới nhất" }, { value: "AM", label: "Ca sáng" }, { value: "PM", label: "Ca chiều" }];
const PAGE = 10;

export function Screener() {
  return <><PageHeading title="Quét toàn sàn" description="Xếp hạng và nhóm cần thận trọng theo từng ca quét, kèm mức bằng chứng kiểm định của danh sách."/><Guard><ScreeningExperience/></Guard></>;
}
export function TierBadge({ tier }: { tier: string }) {
  return <Tip text={tierLabels[tier]?.note ?? tier}><Badge tone={tierTone[tier] ?? "neutral"} icon={FlaskConical}>{tierLabels[tier]?.name ?? tier}</Badge></Tip>;
}
function Heat({ value, tone }: { value: number | null | undefined; tone: "positive" | "info" | "negative" }) {
  return <span className={styles.heat} data-tone={tone} style={{ ["--v" as string]: value ?? 0 }}>{value == null ? "—" : `${formatNumber(value, 0)}%`}</span>;
}
function ScreeningExperience() {
  const [slot, setSlot] = useState<SlotFilter>(slotFromUrl);
  const [version, setVersion] = useState(0);
  const [board, setBoard] = useState<ScreeningBoard>();
  const [error, setError] = useState<Error>(), [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<{ runId: string; symbol: string }>();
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
  // Quay lại từ trang khác (Back): đưa dòng đã bấm về đúng vị trí trên màn hình sau khi bảng đã render.
  useLayoutEffect(() => {
    if (!board) return;
    const anchor = takeAnchor();
    if (!anchor) return;
    const restore = () => {
      const row = document.querySelector<HTMLElement>(`[data-row="${CSS.escape(`${anchor.group}:${anchor.symbol}`)}"]`);
      if (!row) return;
      const scroller = row.closest<HTMLElement>("[role=\"region\"]");
      if (scroller) { scroller.scrollLeft = anchor.scrollLeft; scroller.scrollTop = anchor.scrollTop; }
      window.scrollTo({ top: row.getBoundingClientRect().top + window.scrollY - anchor.top, behavior: "instant" });
    };
    restore();
    // Router có thể đặt lại vị trí cuộn sau lần render đầu: áp lại ở khung hình kế tiếp.
    const id = requestAnimationFrame(() => requestAnimationFrame(restore));
    return () => cancelAnimationFrame(id);
  }, [board]);
  const open = useCallback((row: BoardRow) => board && setSelected({ runId: board.run.run_id, symbol: row.symbol }), [board]);
  return <div className={styles.board} tabIndex={-1} aria-label="Kết quả quét toàn sàn">
    <div className={styles.toolbar}>
      <Segmented label="Chọn ca quét" options={slotButtons} value={slot} onChange={v => { shown.current = undefined; slotToUrl(v); setSlot(v); }}/>
      <button className={kit.btn} onClick={() => { shown.current = undefined; setVersion(v => v + 1); }} disabled={loading}><RefreshCw size={16}/>{loading ? "Đang cập nhật…" : "Kiểm tra bản mới"}</button>
    </div>
    {quotaOut && !board && <Card tone="warn"><div className={styles.empty} role="status"><h2>Đã dùng hết lượt xem quét hôm nay</h2><p>Hạn mức đặt lại lúc 00:00 giờ Việt Nam. Nâng gói để có thêm lượt xem.</p><Link className={kit.btnPrimary} href="/plans">Xem các gói phân tích</Link></div></Card>}
    {!board && !quotaOut && notReady && <Card><div className={styles.empty} role="status"><h2>Chưa có kết quả được công bố</h2><p>Kết quả sẽ xuất hiện tại đây khi ca quét hoàn tất.</p></div></Card>}
    {!board && !quotaOut && !notReady && error && <><ErrorNotice error={error}/><button className={kit.btn} onClick={() => setVersion(v => v + 1)}>Thử lại</button></>}
    {!board && !error && <div className={styles.skeleton} role="status" aria-label="Đang tải kết quả quét"/>}
    {board && run && <>
      <div className={kit.statGrid}>
        <StatCard icon={Layers} tone="info" label="Số mã quét" value={formatNumber(run.n_listed, 0)} hint={`${slotLabels[run.slot] ?? run.slot} · phiên ${formatDate(run.session)}`}/>
        <StatCard icon={ListOrdered} tone="positive" label="Được xếp hạng" value={formatNumber(run.n_ranked_overall, 0)} accent hint={`${run.n_ranked_distribution} mã có nhóm phân phối`}/>
        <StatCard icon={Ban} tone="negative" label="Bị loại / chưa xếp hạng" value={formatNumber(board.excluded.length, 0)} hint={Object.keys(run.rejection_summary).length ? "Xem lý do ở cuối trang" : undefined}/>
        <StatCard icon={FlaskConical} tone={tierTone[run.composite_tier] === "positive" ? "positive" : "warn"} label="Mức bằng chứng" value={<TierBadge tier={run.composite_tier}/>} hint={board.quota.limit == null ? "Không giới hạn lượt xem" : `Còn ${board.quota.remaining}/${board.quota.limit} lượt xem hôm nay`}/>
      </div>
      <Notice tone="info">
        <b>{tierLabels[run.composite_tier]?.name}.</b> {tierLabels[run.composite_tier]?.note} {slotInput[run.input_kind]} Dữ liệu giá ngày {formatDate(run.data_session)}, công bố {formatDateTime(run.generated_at)} (giờ Việt Nam).
      </Notice>
      {quotaOut && <Notice tone="warn" role="status">Đã dùng hết lượt xem quét hôm nay. Đang giữ kết quả đã tải; hạn mức đặt lại lúc 00:00 giờ Việt Nam. <Link href="/plans" style={{ color: "var(--accent)" }}>Xem các gói</Link></Notice>}
      {!quotaOut && (stale || error) && <Notice tone="warn" role="status">Đang hiển thị kết quả gần nhất. {stale ? `Giá của ca này thuộc phiên ${formatDate(run.data_session)}, trễ so với phiên quét ${formatDate(run.session)}. ` : ""}{error ? "Chưa cập nhật được bản mới; sẽ tự thử lại." : ""}</Notice>}
      <Collapsible title="Cách tính điểm tổng hợp">
        <p className={styles.meta}>Điểm tổng hợp so chéo toàn sàn, chỉ dùng các yếu tố có bằng chứng ngoài mẫu. Dấu (+) nghĩa là càng cao càng tốt, (−) nghĩa là càng thấp càng tốt.</p>
        <div className={styles.chips}>{Object.entries(run.composite_factors).map(([name, sign]) => <Badge key={name} tone={(sign ?? 0) > 0 ? "positive" : "info"}>{factorNames[name] ?? name} ({(sign ?? 0) > 0 ? "+" : "−"})</Badge>)}</div>
      </Collapsible>
      <BoardTable tone="positive" icon={TrendingUp} title="Xếp hạng cao nhất" description="Thứ tự theo điểm tổng hợp so chéo toàn sàn. Thứ hạng cao không phải cam kết tăng giá." group="OVERALL" runId={run.run_id} rows={board.groups.OVERALL} loading={loading} onSelect={open} session={run.session} runTier={run.composite_tier}/>
      <BoardTable tone="negative" icon={ShieldAlert} title="Cần thận trọng" description="Mã có điểm nhóm phân phối cao nhất: dấu hiệu áp lực bán, không phải danh sách mã kém chất lượng nhất." group="DISTRIBUTION" runId={run.run_id} rows={board.groups.DISTRIBUTION} loading={loading} onSelect={open} session={run.session} runTier={run.composite_tier}/>
      {board.excluded.length > 0 && <Collapsible title={`${board.excluded.length} mã bị loại hoặc chưa đủ điều kiện xếp hạng`}>
        {Object.keys(run.rejection_summary).length > 0 && <div className={styles.chips}>{Object.entries(run.rejection_summary).map(([k, v]) => <Badge key={k} tone="neutral">{rejectionLabels[k] ?? k}: {v}</Badge>)}</div>}
        <TableWrap label="Mã bị loại"><table className={kit.table}><thead><tr><th>Mã</th><th>Sàn</th><th className={kit.table}>Ngành</th><th style={{ textAlign: "left" }}>Lý do loại</th></tr></thead><tbody>{board.excluded.map(row => <tr key={row.symbol}><td className="mono">{row.symbol}</td><td style={{ textAlign: "left" }}>{row.exchange}</td><td style={{ textAlign: "left" }}>{row.sector ?? "—"}</td><td style={{ textAlign: "left" }}>{row.rejection_reasons.map(r => rejectionLabels[r] ?? r).join(" · ") || "—"}</td></tr>)}</tbody></table></TableWrap>
      </Collapsible>}
      <ModelDisclaimer kind="screening"/>
    </>}
    {selected && <StockDetail key={`${selected.runId}:${selected.symbol}`} runId={selected.runId} symbol={selected.symbol} session={board?.run.session} onClose={() => setSelected(undefined)}/>}
  </div>;
}
function BoardTable({ group, runId, tone, icon, title, description, rows, loading, onSelect, session, runTier }: { group: string; runId: string; tone: "positive" | "negative"; icon: typeof TrendingUp; title: string; description: string; rows: BoardRow[]; loading: boolean; onSelect: (row: BoardRow) => void; session: string; runTier: string }) {
  const [shownCount, setShownCount] = useState(() => getShown(runId, group, PAGE));
  const remember = (e: React.MouseEvent<HTMLElement>, symbol: string) => {
    const row = e.currentTarget.closest("tr");
    const scroller = e.currentTarget.closest<HTMLElement>("[role=\"region\"]");
    if (row) saveAnchor({ group, symbol, top: row.getBoundingClientRect().top, scrollLeft: scroller?.scrollLeft ?? 0, scrollTop: scroller?.scrollTop ?? 0 });
  };
  const visible = rows.slice(0, shownCount);
  return <Card tone={tone} icon={icon} title={title} action={<Badge tone={tone}>{rows.length} mã</Badge>}>
    <p className={styles.meta}>{description}</p>
    <div aria-busy={loading}><TableWrap label={title}><div className={styles.scroll}>
      <table className={kit.table}>
        <caption className={kit.visuallyHidden}>{title}. Giá VND, GTGD trung bình 20 phiên.</caption>
        <thead><tr>
          <th scope="col" className={kit.stickyCol}>Mã</th><th scope="col">Điểm tiêu chí</th><th scope="col">Tổng hợp (z)</th><th scope="col" className={kit.table}>Đánh giá</th><th scope="col">Nhãn</th>
          <th scope="col">{groupLabels.strong}</th><th scope="col">{groupLabels.accumulation}</th><th scope="col">{groupLabels.distribution}</th><th scope="col">Giá (₫)</th><th scope="col">% 1 phiên</th><th scope="col">GTGD 20 phiên</th>
        </tr></thead>
        <tbody>{visible.map(row => { const p = price(row), v = volume(row); return <tr key={row.symbol} data-row={`${group}:${row.symbol}`}>
          <th scope="row" className={kit.stickyCol}><div className={styles.sym}><span className={styles.rank}>{String(row.rank).padStart(2, "0")}</span><div><button className={styles.symBtn} onClick={() => onSelect(row)}>{row.symbol}</button><span className={styles.sub}>{row.exchange}{row.sector ? ` · ${row.sector}` : ""}</span></div><Link className={styles.go} href={`/analysis?symbol=${encodeURIComponent(row.symbol)}&target_session=${encodeURIComponent(session)}`} onClick={e => remember(e, row.symbol)} aria-label={`Phân tích Quant ${row.symbol}`} title="Phân tích Quant chi tiết"><ArrowUpRight size={15}/></Link></div></th>
          <td><div className={styles.scoreCell}><Meter size="sm" value={row.overall_score}/><span className="mono" style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{formatNumber(row.overall_score, 1)}</span></div></td>
          <td style={{ fontFamily: "var(--font-mono)" }}>{formatNumber(row.composite, 2)}</td>
          <td style={{ textAlign: "left" }}>{row.assessment ? <Badge tone={assessmentTone[row.assessment] ?? "neutral"}>{assessmentAll[row.assessment] ?? row.assessment}</Badge> : "—"}{row.tier !== runTier && <> <TierBadge tier={row.tier}/></>}</td>
          <td style={{ textAlign: "left" }}>{row.label ? <Badge tone={row.label === "HIDDEN_GEM" ? "model" : "positive"}>{labelNames[row.label]}</Badge> : <span className={kit.muted}>—</span>}</td>
          <td><Heat value={row.group_scores.strong} tone="positive"/></td><td><Heat value={row.group_scores.accumulation} tone="info"/></td><td><Heat value={row.group_scores.distribution} tone="negative"/></td>
          <td style={{ fontFamily: "var(--font-mono)" }}>{formatPrice(p?.close)}</td><td><Arrow value={p?.pct_change_1d}/></td><td style={{ fontFamily: "var(--font-mono)" }}>{formatVndCompact(v?.adv20_value_vnd)}</td>
        </tr>; })}</tbody>
      </table>
      {!rows.length && <p role="status" className={styles.empty}>Chưa có mã phù hợp trong nhóm này.</p>}
    </div></TableWrap></div>
    {rows.length > shownCount && <button className={`${kit.btn} ${styles.more}`} onClick={() => setShownCount(c => { const n = c + PAGE * 4; setShown(runId, group, n); return n; })}>Hiện thêm ({rows.length - shownCount} mã)</button>}
  </Card>;
}
