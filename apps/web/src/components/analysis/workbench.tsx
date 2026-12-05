"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, isQuotaError, pollJob, PollTimeoutError } from "@/lib/api/client";
import { formatDateTime } from "@/lib/api/format";
import type { AnalysisJob, AnalysisOptions } from "@/lib/api/types";
import { Search } from "lucide-react";
import { Card, kit } from "../kit/kit";
import { Guard } from "../account/session";
import { ErrorNotice, useResource } from "../account/common";
import { PageHeading } from "../ui";
import { ReportView } from "./report-view";
import styles from "./analysis.module.css";

const jobText: Record<AnalysisJob["status"], string> = { QUEUED: "Đã tiếp nhận, đang chờ xử lý", RUNNING: "Đang phân tích", DONE: "Đã hoàn tất", FAILED: "Không hoàn tất" };
const errorText: Record<string, string> = {
  SYMBOL_SNAPSHOT_INELIGIBLE: "Mã này chưa đủ điều kiện phân tích trong phiên đã chọn.",
  INVALID_SYMBOL: "Mã không hợp lệ.",
  ACTIVE_LIMIT_REACHED: "Các yêu cầu trước đang được xử lý. Vui lòng chờ hoàn thành.",
  ANALYSIS_QUOTA_EXCEEDED: "Bạn đã dùng hết hạn mức yêu cầu hôm nay. Hạn mức đặt lại lúc 00:00 giờ Việt Nam.",
};

export function Analysis() {
  return <><PageHeading title="Phân tích Quant" description="Phân tích một mã: chất lượng dữ liệu, biến động, chế độ thị trường, nón giá và kế hoạch giao dịch, kèm kiểm định hiệu chỉnh."/><Guard><Workbench/></Guard></>;
}
function Workbench() {
  const router = useRouter(), query = useSearchParams();
  const options = useResource<AnalysisOptions>(signal => api.analysisOptions(query.get("target_session") ?? undefined, signal), [query.get("target_session")]);
  const history = useResource(signal => api.listAnalyses(undefined, signal));
  const [symbol, setSymbol] = useState((query.get("symbol") ?? "").toUpperCase());
  const [account, setAccount] = useState("");
  const [job, setJob] = useState<AnalysisJob>();
  const [error, setError] = useState<Error>(), [busy, setBusy] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const abort = useRef<AbortController>(null);
  const reportRef = useRef<HTMLDivElement>(null);
  const fromQuery = (query.get("symbol") ?? "").toUpperCase();
  useEffect(() => { if (fromQuery) setSymbol(fromQuery); }, [fromQuery]);
  useEffect(() => () => abort.current?.abort(), []);
  const items = options.data?.items ?? [];
  const known = items.find(i => i.symbol === symbol);
  const quota = isQuotaError(error) || (error instanceof ApiError && error.is("ACTIVE_LIMIT_REACHED"));

  async function follow(first: AnalysisJob) {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setJob(first);
    try {
      const done = first.status === "DONE" || first.status === "FAILED" ? first : await pollJob(api, first.job_id, { signal: controller.signal, onUpdate: setJob });
      setJob(done);
      if (done.status === "FAILED") setError(new Error(done.error?.message || "Phân tích không hoàn tất."));
      else history.reload();
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(err instanceof PollTimeoutError ? new Error("Quá thời gian chờ kết quả. Kiểm tra lại trong lịch sử yêu cầu.") : err as Error);
    }
  }
  async function submit() {
    if (busy || !symbol) return;
    setBusy(true); setError(undefined); setJob(undefined); setFormOpen(false);
    router.replace(`/analysis?symbol=${encodeURIComponent(symbol)}${query.get("target_session") ? `&target_session=${encodeURIComponent(query.get("target_session")!)}` : ""}`, { scroll: false });
    try {
      const size = Number(account.replace(/[^\d]/g, ""));
      const created = await api.createAnalysis({ symbol, target_session: options.data?.target_session, ...(size > 0 ? { sizing: { account_size_vnd: size } } : {}) });
      await follow(created);
    } catch (err) { setError(err as Error); }
    finally { setBusy(false); }
  }
  async function open(id: string) {
    setError(undefined);
    try { const loaded = await api.analysisJob(id); setSymbol(loaded.symbol); setJob(loaded); reportRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }
    catch (err) { setError(err as Error); }
  }
  const message = error instanceof ApiError && errorText[error.code] ? new ApiError(error.status, error.code, errorText[error.code]) : error;
  const done = job?.status === "DONE" && !!job.report && !formOpen;
  const running = !!job && (job.status === "QUEUED" || job.status === "RUNNING");
  return <div className={styles.page}>
    {done ? <div className={styles.bar}><span>Báo cáo cho <b>{job!.symbol}</b>{account ? ` · vốn tham chiếu ${account} ₫` : ""}</span><button className={kit.btn} onClick={() => setFormOpen(true)}><Search size={16}/>Phân tích mã khác</button></div>
    : <Card title="Yêu cầu phân tích" icon={Search} tone="accent"><form className={styles.request} onSubmit={e => { e.preventDefault(); void submit(); }}>
      <label>Mã cổ phiếu<input list="analysis-symbols" value={symbol} onChange={e => setSymbol(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 16))} placeholder="Ví dụ FPT" autoComplete="off" spellCheck={false} aria-describedby="symbol-hint"/>
        <datalist id="analysis-symbols">{items.map(i => <option key={i.symbol} value={i.symbol}>{i.exchange}</option>)}</datalist></label>
      <label>Vốn tham chiếu (VND, không bắt buộc)<input inputMode="numeric" value={account} onChange={e => setAccount(e.target.value.replace(/[^\d]/g, "").replace(/\B(?=(\d{3})+(?!\d))/g, "."))} placeholder="500.000.000" autoComplete="off"/></label>
      <button className={kit.btnPrimary} disabled={busy || running || !symbol || (!!options.data && !known)}>{busy || running ? "Đang phân tích…" : "Tạo phân tích"}</button>
      <p id="symbol-hint" className={styles.hint} style={{ gridColumn: "1 / -1" }}>{options.data ? `Phiên dữ liệu ${options.data.target_session.split("-").reverse().join("/")} · ${items.filter(i => i.eligible).length}/${items.length} mã đủ điều kiện phân tích.` : "Đang tải danh sách mã…"}{symbol && options.data && !known ? " Mã này không có trong danh sách hỗ trợ." : known && !known.eligible ? " Mã này chưa đủ điều kiện, yêu cầu có thể bị từ chối." : ""} Mỗi yêu cầu được nhận tính vào hạn mức ngày.</p>
    </form></Card>}
    <ErrorNotice error={message}/>
    {quota && <p className={styles.hint}><Link href="/plans" style={{ color: "var(--accent)", textDecoration: "underline" }}>Xem các gói phân tích</Link> để tăng hạn mức.</p>}
    <div ref={reportRef}/>
    {running && <Card tone="info" title={`Đang phân tích ${job!.symbol}`}><div role="status" aria-live="polite" style={{ display: "grid", gap: 12 }}><p className={styles.hint}>{jobText[job!.status]} · {Math.round(job!.progress * 100)}%</p><div className={styles.progress}><i style={{ width: `${Math.max(4, job!.progress * 100)}%` }}/></div></div></Card>}
    {job?.status === "DONE" && job.report && <ReportView report={job.report}/>}
    {history.data && history.data.items.length > 0 && <Card title="Yêu cầu gần đây"><ul className={styles.jobs}>{history.data.items.slice(0, 8).map(j => <li key={j.job_id}><span><b>{j.symbol}</b> · {formatDateTime(j.created_at)}</span><span>{jobText[j.status]} {j.status === "DONE" && <button className={styles.link} onClick={() => void open(j.job_id)}>Xem báo cáo</button>}</span></li>)}</ul></Card>}
  </div>;
}
