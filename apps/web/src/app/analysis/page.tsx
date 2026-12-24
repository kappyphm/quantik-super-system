"use client";

import { LoadingText } from "@/components/loading-text";
import { AnalysisQuotaEnded, ExpiryReminder } from "@/components/plan-notice";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Suspense,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  AppShell,
  ErrorNotice,
  Panel,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import {
  analysisJobErrorMessage,
  createAnalysis,
  errorMessage,
  getAnalysis,
  getMe,
  getLatestReportBySymbol,
  listAnalyses,
  type AnalysisJob,
  type LatestReportResponse,
  type MeResponse,
} from "@/lib/api";
import {
  analysisStatusLabel,
  formatDateTime,
  isFailedAnalysisStatus,
  isTerminalAnalysisStatus,
} from "@/lib/format";
import { useT } from "@/lib/i18n";
import { FULL_REPORT_ID, FullReportPanel } from "@/full-report/full-report-panel";
import { QuantReport } from "./report-view";

const SYMBOL_PATTERN = /^[A-Z0-9]{2,16}$/;
const POLL_INTERVAL_MS = 3000;
const HISTORY_PAGE = 10;

type Saved =
  | { state: "idle" }
  | { state: "loading"; symbol: string }
  | { state: "found"; symbol: string; data: LatestReportResponse }
  | { state: "none"; symbol: string }
  | { state: "error"; symbol: string; message: string };

function AnalysisContent() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const searchParams = useSearchParams();
  const rawSymbol = (searchParams.get("symbol") ?? "").trim().toUpperCase();
  const urlSymbol = SYMBOL_PATTERN.test(rawSymbol) ? rawSymbol : "";
  const [symbol, setSymbol] = useState(urlSymbol);
  const [syncedSymbol, setSyncedSymbol] = useState(urlSymbol);
  const [submitting, setSubmitting] = useState(false);
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<Saved>({ state: "idle" });
  const [reloadKey, setReloadKey] = useState(0);
  const [history, setHistory] = useState<AnalysisJob[]>([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const historyLoading = !historyLoaded;
  const submitLock = useRef(false);
  const [me, setMe] = useState<MeResponse | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [pages, setPages] = useState<(string | null)[]>([null]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);

  // The URL is the source of truth for the selected symbol: a new ?symbol=
  // resets the input and drops anything shown for the previous symbol.
  if (syncedSymbol !== urlSymbol) {
    setSyncedSymbol(urlSymbol);
    setSymbol(urlSymbol);
    setJob(null);
    setError(null);
    setSaved(urlSymbol ? { state: "loading", symbol: urlSymbol } : { state: "idle" });
  }

  // The tab names the stock, so several open reports can be told apart.
  useEffect(() => {
    document.title = `${urlSymbol ? t("phan_tich_ma_title", { symbol: urlSymbol }) : t("phan_tich_quant")} · QuanTik`;
  }, [urlSymbol, t]);

  function loadHistory(cursor: string | null = pages[pages.length - 1] ?? null) {
    return listAnalyses(HISTORY_PAGE, cursor)
      .then((response) => {
        setHistory(response.jobs);
        setNextCursor(response.next_cursor);
      })
      .catch((err: unknown) => {
        if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
      })
      .finally(() => {
        setHistoryLoaded(true);
      });
  }

  function loadUsage() {
    getMe()
      .then(setMe)
      .catch(() => setMe(null));
  }

  function goToPage(next: (string | null)[]) {
    setPages(next);
    setHistoryLoaded(false);
    void loadHistory(next[next.length - 1] ?? null);
  }

  useEffect(() => {
    if (ready) loadUsage();
  }, [ready]);

  useEffect(() => {
    if (ready) void loadHistory();
    // Chỉ tải lịch sử khi đã đăng nhập.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  useEffect(() => {
    if (job && isTerminalAnalysisStatus(job.status)) {
      void loadHistory();
      loadUsage();
    }
    // Làm mới lịch sử khi job hiện tại kết thúc.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.status]);

  // Opening /analysis?symbol=X only reads the latest saved report (no quota).
  useEffect(() => {
    if (!ready || !urlSymbol) return;
    let cancelled = false;
    getLatestReportBySymbol(urlSymbol)
      .then((data) => {
        if (cancelled) return;
        setSaved(data ? { state: "found", symbol: urlSymbol, data } : { state: "none", symbol: urlSymbol });
      })
      .catch((err: unknown) => {
        if (cancelled || redirectIfAuthError(err, router)) return;
        setSaved({ state: "error", symbol: urlSymbol, message: errorMessage(err) });
      });
    return () => {
      cancelled = true;
    };
  }, [ready, urlSymbol, reloadKey, router]);

  /** A report that has just been made is the latest one, also after a later request fails. */
  function keepAsSaved(done: AnalysisJob) {
    if (!done.report || !done.job_id || !done.symbol) return;
    const next = {
      state: "found" as const,
      symbol: done.symbol,
      data: { report_id: done.report_id ?? "", job_id: done.job_id, symbol: done.symbol, created_at: done.created_at ?? null, report: done.report },
    };
    // The reader may have moved on to another symbol while this one was running.
    setSaved((current) => (current.state !== "idle" && current.symbol === next.symbol ? next : current));
  }

  async function openHistoryJob(jobId: string, jobSymbol?: string) {
    setError(null);
    if (jobSymbol && jobSymbol !== urlSymbol) {
      router.replace(`/analysis?symbol=${encodeURIComponent(jobSymbol)}`, { scroll: false });
    }
    try {
      const response = await getAnalysis(jobId);
      setJob(response);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    }
  }

  useEffect(() => {
    if (!job?.job_id || isTerminalAnalysisStatus(job.status)) return;
    const jobId = job.job_id;
    let cancelled = false;
    const timer = setInterval(() => {
      getAnalysis(jobId)
        .then((response) => {
          if (cancelled) return;
          setJob(response);
          keepAsSaved(response);
        })
        .catch((err: unknown) => {
          if (!cancelled && !redirectIfAuthError(err, router)) {
            setError(errorMessage(err));
          }
        });
    }, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [job, router]);

  // The only place that sends POST /analyses (and so uses one quota unit).
  async function createReport() {
    if (!urlSymbol || submitLock.current) return;
    submitLock.current = true;
    setConfirming(false);
    setError(null);
    setJob(null);
    setSubmitting(true);
    try {
      const response = await createAnalysis(urlSymbol);
      setJob(response);
      keepAsSaved(response);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setSubmitting(false);
      submitLock.current = false;
    }
  }

  function reloadSaved() {
    if (!urlSymbol) return;
    // A running request keeps its progress; dropping it would invite a second paid one.
    if (!jobActive) setJob(null);
    setSaved({ state: "loading", symbol: urlSymbol });
    setReloadKey((key) => key + 1);
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = symbol.trim().toUpperCase();
    if (!SYMBOL_PATTERN.test(normalized)) {
      setError(t("ma_chung_khoan_khong_hop_le"));
      return;
    }
    if (normalized === urlSymbol) {
      reloadSaved();
      return;
    }
    router.replace(`/analysis?symbol=${encodeURIComponent(normalized)}`, { scroll: false });
  }

  // Never show a job that belongs to a different symbol than the one selected.
  const shownJob = job && (!urlSymbol || job.symbol === urlSymbol) ? job : null;
  const failed = shownJob !== null && isFailedAnalysisStatus(shownJob.status);
  const jobActive = shownJob !== null && !isTerminalAnalysisStatus(shownJob.status);
  const savedHere = saved.state !== "idle" && saved.symbol === urlSymbol ? saved : null;
  const usage = me?.usage?.analysis ?? null;
  const activeLimit = typeof me?.plan?.active_limit === "number" ? me.plan.active_limit : null;
  const activeJobs = new Set([
    ...history.filter((item) => !isTerminalAnalysisStatus(item.status)).map((item) => item.job_id),
    ...(jobActive && shownJob ? [shownJob.job_id] : []),
  ]).size;
  const viewReport = shownJob ? (shownJob.report ?? null) : savedHere?.state === "found" ? savedHere.data.report : null;
  const viewCreated = shownJob ? shownJob.created_at : savedHere?.state === "found" ? savedHere.data.created_at : null;
  // A report opened from the history that is not the latest one for this symbol.
  const older = Boolean(shownJob?.report) && savedHere?.state === "found" && (shownJob?.report?.generated_at ?? "") < (savedHere.data.report?.generated_at ?? "");
  const quotaEnded = usage != null && usage.remaining === 0;
  const usageText = usage ? t("con_luot_hom_nay", { remaining: usage.remaining, limit: usage.limit }) : t("chua_tai_duoc_luot");
  const confirmBox = (
    <div className="motion-pop grid gap-3 rounded border border-[var(--accent)] p-4" role="group" aria-label={t("xac_nhan_gui_yeu_cau")}>
      <p className="text-sm">{t("xac_nhan_dung_luot", { symbol: urlSymbol })}</p>
      <div className="grid grid-cols-2 gap-2.5">
        <button type="button" className="btn-secondary" onClick={() => setConfirming(false)}>
          {t("huy")}
        </button>
        <button type="button" className="btn-primary" autoFocus onClick={() => void createReport()}>
          {t("xac_nhan")}
        </button>
      </div>
    </div>
  );

  if (!ready) {
    return (
      <AppShell
        title={t("phan_tich_quant")}
        description={t("hieu_tin_hieu_xem_cac_kich_ban_va_biet_nhung_rui")}
      >
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell
      title={t("phan_tich_quant")}
      // With a report on screen the conclusion comes first, so the page intro steps aside.
      description={viewReport ? undefined : t("hieu_tin_hieu_xem_cac_kich_ban_va_biet_nhung_rui")}
      actions={
        <form onSubmit={onSubmit} className="flex items-center gap-2.5">
          <input
            id="analysis-symbol"
            type="text"
            aria-label={t("ma_chung_khoan")}
            placeholder="FPT"
            value={symbol}
            onChange={(event) => setSymbol(event.target.value.toUpperCase())}
            required
            autoComplete="off"
            className="min-h-11 w-32 rounded border border-[var(--border)] bg-[var(--surface)] px-3 font-mono uppercase"
          />
          <button type="submit" className="btn-secondary">
            {t("chon_ma")}
          </button>
        </form>
      }
    >
      <div className="flex flex-col gap-6">

        {error ? <ErrorNotice message={error} /> : null}

        <ExpiryReminder me={me} />

        {urlSymbol && viewReport ? (
          <section className="panel grid gap-3 px-5 py-3 max-[640px]:px-4" aria-label={t("phan_tich_ma_title", { symbol: urlSymbol })}>
            {confirming ? (
              confirmBox
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-2.5">
                <p className="text-sm text-[var(--muted)]">
                  {quotaEnded ? t("het_luot_phan_tich_ngan", { limit: usage.limit }) : usageText}
                  {viewCreated ? <span className={older ? "" : "max-[640px]:hidden"}> · {t(older ? "bao_cao_cu_tao_luc" : "bao_cao_gan_nhat_tao_luc", { time: formatDateTime(viewCreated) })}</span> : null}
                </p>
                <div className="flex flex-wrap gap-2.5 max-[640px]:w-full max-[640px]:[&>*]:flex-1">
                  {viewReport.deep ? (
                    <a href={`#${FULL_REPORT_ID}`} className="btn-secondary min-h-11">
                      {t("den_bao_cao_tong_quat")}
                    </a>
                  ) : null}
                  {older ? (
                    <button type="button" className="btn-secondary min-h-11" onClick={() => setJob(null)}>
                      {t("xem_bao_cao_gan_nhat")}
                    </button>
                  ) : null}
                  {!quotaEnded ? (
                    <button type="button" className="btn-primary min-h-11" disabled={submitting} onClick={() => setConfirming(true)}>
                      {t("phan_tich_lai")}
                    </button>
                  ) : me?.plan.price_vnd === 0 ? (
                    <Link href="/plans" className="btn-primary min-h-11">
                      {t("xem_goi_pro")}
                    </Link>
                  ) : null}
                </div>
              </div>
            )}
          </section>
        ) : urlSymbol ? (
          <Panel title={t("phan_tich_ma_title", { symbol: urlSymbol })}>
            <div className="grid gap-3 px-[22px] py-5 max-[640px]:px-4" aria-live="polite">
              <p className="text-sm">
                {usageText}
                {activeLimit != null ? ` · ${t("dang_xu_ly_n", { active: activeJobs, limit: activeLimit })}` : ""}
              </p>
              <p className="text-sm text-[var(--muted)]">
                {jobActive
                  ? t("dang_phan_tich_ma", { symbol: urlSymbol })
                  : savedHere?.state === "loading"
                    ? t("dang_tim_bao_cao_da_luu")
                    : savedHere?.state === "found"
                      ? t("bao_cao_gan_nhat_tao_luc", {
                          time: savedHere.data.created_at ? formatDateTime(savedHere.data.created_at) : "-",
                        })
                      : savedHere?.state === "none"
                        ? t("chua_co_bao_cao_cho_ma")
                        : savedHere?.state === "error"
                          ? t("chua_tai_duoc_bao_cao")
                          : null}
              </p>
              {savedHere?.state === "error" || (shownJob && savedHere?.state === "found") ? (
                <div className="flex flex-wrap gap-2.5">
                  {shownJob && savedHere?.state === "found" ? (
                    <button type="button" className="btn-secondary" onClick={() => setJob(null)}>
                      {t("xem_bao_cao_gan_nhat")}
                    </button>
                  ) : null}
                  {savedHere?.state === "error" ? (
                    <button type="button" className="btn-secondary" onClick={() => reloadSaved()}>
                      {t("tai_lai")}
                    </button>
                  ) : null}
                </div>
              ) : null}
              {quotaEnded && me ? (
                <AnalysisQuotaEnded me={me} />
              ) : confirming ? (
                confirmBox
              ) : (
                <>
                  <button
                    type="button"
                    className="btn-primary min-h-11 w-full"
                    disabled={submitting || jobActive || savedHere?.state === "loading"}
                    onClick={() => setConfirming(true)}
                  >
                    {submitting ? t("dang_gui_yeu_cau") : t("gui_yeu_cau_quant", { symbol: urlSymbol })}
                  </button>
                  <p className="text-xs text-[var(--muted)]">{t("tao_bao_cao_moi_hint")}</p>
                </>
              )}
            </div>
          </Panel>
        ) : (
          <p className="notice">{t("chon_ma_de_xem_bao_cao")}</p>
        )}

        {savedHere?.state === "error" ? <ErrorNotice message={savedHere.message} /> : null}

        {viewReport ? (
          <QuantReport report={viewReport} />
        ) : shownJob ? (
          <section className="panel p-5 max-[640px]:p-3" aria-live="polite">
            <div className="aurora-card aurora-strip -mx-5 -mt-5 mb-4 border-b border-[var(--border)] px-5 py-4 max-[640px]:-mx-3 max-[640px]:-mt-3 max-[640px]:px-3">
              <h2 className="text-lg font-semibold">
                {urlSymbol} · {analysisStatusLabel(shownJob.status)}
              </h2>
              <p className="mt-1 text-sm text-[var(--muted)]">
                {t("gui_luc", { time: viewCreated ? formatDateTime(viewCreated) : "-" })}
              </p>
            </div>
            {jobActive ? (
              <div className="mt-4">
                <div className="progress-track" aria-hidden="true">
                  <span />
                </div>
                <p className="mt-3 text-sm text-[var(--muted)]">{t("dang_phan_tich_hint")}</p>
              </div>
            ) : null}
            {failed && (shownJob.error_code || shownJob.error_detail) ? (
              <div className="mt-4">
                <ErrorNotice message={analysisJobErrorMessage(shownJob.error_code, shownJob.error_detail)} />
              </div>
            ) : null}
          </section>
        ) : null}

        {viewReport ? <FullReportPanel key={`${viewReport.symbol}-${viewReport.generated_at}`} report={viewReport} createdAt={viewCreated} /> : null}

        <Panel title={t("lich_su_yeu_cau")}>
          {historyLoading ? (
            <LoadingText className="px-[22px] py-4" />
          ) : history.length === 0 ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">{t("chua_co_yeu_cau_phan_tich_nao")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-left">
                    <th className="px-[22px] py-3 font-medium">{t("ma_2")}</th>
                    <th className="py-3 font-medium">{t("cot_phien")}</th>
                    <th className="py-3 font-medium">{t("trang_thai")}</th>
                    <th className="py-3 font-medium">{t("gui_luc_cot")}</th>
                    <th className="py-3 pr-[22px] font-medium">{t("thao_tac")}</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((item) => (
                    <tr key={item.job_id ?? `${item.symbol}-${item.created_at}`} className="border-b border-[var(--border)]">
                      <td className="px-[22px] py-3 font-mono font-medium">{item.symbol ?? "-"}</td>
                      <td className="py-3 font-mono">{item.report?.last_session ?? "-"}</td>
                      <td className="py-3">{analysisStatusLabel(item.status)}</td>
                      <td className="py-3">{item.created_at ? formatDateTime(item.created_at) : "-"}</td>
                      <td className="py-3 pr-[22px]">
                        {item.job_id ? (
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => void openHistoryJob(item.job_id as string, item.symbol)}
                          >
                            {t("xem_yeu_cau")}
                          </button>
                        ) : (
                          "-"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex flex-wrap gap-2.5 px-[22px] py-4">
            <button type="button" className="btn-secondary" onClick={() => goToPage(pages)}>
              {t("cap_nhat")}
            </button>
            <button type="button" className="btn-secondary" disabled={pages.length <= 1} onClick={() => goToPage(pages.slice(0, -1))}>
              {t("trang_truoc")}
            </button>
            <button type="button" className="btn-secondary" disabled={!nextCursor} onClick={() => goToPage([...pages, nextCursor])}>
              {t("trang_sau")}
            </button>
          </div>
        </Panel>
      </div>
    </AppShell>
  );
}

function LoadingFallback() {
  const t = useT();
  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-8">
      <p>{t("dang_tai")}</p>
    </main>
  );
}

export default function AnalysisPage() {
  return (
    <Suspense
      fallback={<LoadingFallback />}
    >
      <AnalysisContent />
    </Suspense>
  );
}
