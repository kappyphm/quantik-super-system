"use client";

import { LoadingText } from "@/components/loading-text";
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
  getLatestReportBySymbol,
  listAnalyses,
  type AnalysisJob,
  type LatestReportResponse,
} from "@/lib/api";
import {
  analysisStatusLabel,
  formatDateTime,
  isFailedAnalysisStatus,
  isTerminalAnalysisStatus,
} from "@/lib/format";
import { useT } from "@/lib/i18n";
import { QuantReport } from "./report-view";

const SYMBOL_PATTERN = /^[A-Z0-9]{2,16}$/;
const POLL_INTERVAL_MS = 3000;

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

  // The URL is the source of truth for the selected symbol: a new ?symbol=
  // resets the input and drops anything shown for the previous symbol.
  if (syncedSymbol !== urlSymbol) {
    setSyncedSymbol(urlSymbol);
    setSymbol(urlSymbol);
    setJob(null);
    setError(null);
    setSaved(urlSymbol ? { state: "loading", symbol: urlSymbol } : { state: "idle" });
  }

  function loadHistory() {
    return listAnalyses(20)
      .then((response) => {
        setHistory(response.jobs);
      })
      .catch((err: unknown) => {
        if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
      })
      .finally(() => {
        setHistoryLoaded(true);
      });
  }

  useEffect(() => {
    if (ready) void loadHistory();
    // Chỉ tải lịch sử khi đã đăng nhập.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  useEffect(() => {
    if (job && isTerminalAnalysisStatus(job.status)) void loadHistory();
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
          if (!cancelled) setJob(response);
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
    setError(null);
    setJob(null);
    setSubmitting(true);
    try {
      const response = await createAnalysis(urlSymbol);
      setJob(response);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setSubmitting(false);
      submitLock.current = false;
    }
  }

  function reloadSaved() {
    if (!urlSymbol) return;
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
      description={t("hieu_tin_hieu_xem_cac_kich_ban_va_biet_nhung_rui")}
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

        {urlSymbol ? (
          <section className="panel flex flex-wrap items-center justify-between gap-4 p-5 max-[640px]:p-4" aria-live="polite">
            <div className="min-w-0 flex-1 basis-[240px]">
              <p className="font-mono text-lg font-semibold text-[var(--accent)]">{urlSymbol}</p>
              <p className="mt-1 text-sm text-[var(--muted)]">
                {shownJob?.report
                  ? t("bao_cao_vua_tao_phien", { session: shownJob.report.last_session ?? "-" })
                  : jobActive
                    ? t("dang_phan_tich_ma", { symbol: urlSymbol })
                    : savedHere?.state === "loading"
                  ? t("dang_tim_bao_cao_da_luu")
                  : savedHere?.state === "found"
                    ? t("bao_cao_da_luu_phien", {
                        session: savedHere.data.report.last_session ?? "-",
                        time: savedHere.data.created_at ? formatDateTime(savedHere.data.created_at) : "-",
                      })
                    : savedHere?.state === "none"
                      ? t("chua_co_bao_cao_cho_ma")
                      : savedHere?.state === "error"
                        ? t("chua_tai_duoc_bao_cao")
                        : null}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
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
              <button
                type="button"
                className="btn-primary"
                disabled={submitting || jobActive || savedHere?.state === "loading"}
                onClick={() => void createReport()}
              >
                {submitting ? t("dang_gui_yeu_cau") : t("tao_bao_cao_moi_1_luot")}
              </button>
            </div>
            <p className="basis-full text-xs text-[var(--muted)]">{t("tao_bao_cao_moi_hint")}</p>
          </section>
        ) : (
          <p className="notice">{t("chon_ma_de_xem_bao_cao")}</p>
        )}

        {savedHere?.state === "error" ? <ErrorNotice message={savedHere.message} /> : null}

        {shownJob ? (
          <section className="flex flex-col gap-4" aria-live="polite">
            {jobActive ? (
              <div className="panel motion-pop p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="flex items-center gap-2.5 font-medium">
                    <span className="live-dot" aria-hidden="true" />
                    {t("dang_phan_tich_ma", { symbol: shownJob.symbol ?? "" })}
                  </p>
                  <span className="text-sm text-[var(--muted)]">{analysisStatusLabel(shownJob.status)}</span>
                </div>
                <div className="progress-track mt-4" aria-hidden="true">
                  <span />
                </div>
                <p className="mt-3 text-sm text-[var(--muted)]">{t("dang_phan_tich_hint")}</p>
              </div>
            ) : null}

            {failed && (shownJob.error_code || shownJob.error_detail) ? (
              <ErrorNotice message={analysisJobErrorMessage(shownJob.error_code, shownJob.error_detail)} />
            ) : null}

            {shownJob.report != null ? <QuantReport report={shownJob.report} /> : null}
          </section>
        ) : savedHere?.state === "found" ? (
          <QuantReport report={savedHere.data.report} />
        ) : null}

        <Panel title={t("lich_su_phan_tich")}>
          {historyLoading ? (
            <LoadingText className="px-[22px] py-4" />
          ) : history.length === 0 ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">
              {t("chua_co_yeu_cau_phan_tich_nao")}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-left">
                    <th className="px-[22px] py-3 font-medium">{t("ma_2")}</th>
                    <th className="py-3 font-medium">{t("trang_thai")}</th>
                    <th className="py-3 font-medium">{t("thoi_gian_tao_2")}</th>
                    <th className="py-3 pr-[22px] font-medium">{t("bao_cao")}</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((item) => (
                    <tr
                      key={item.job_id ?? `${item.symbol}-${item.created_at}`}
                      className="border-b border-[var(--border)]"
                    >
                      <td className="px-[22px] py-3 font-medium">{item.symbol ?? "-"}</td>
                      <td className="py-3">{analysisStatusLabel(item.status)}</td>
                      <td className="py-3">
                        {item.created_at ? formatDateTime(item.created_at) : "-"}
                      </td>
                      <td className="py-3 pr-[22px]">
                        {item.job_id ? (
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => void openHistoryJob(item.job_id as string, item.symbol)}
                          >
                            {t("xem")}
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
