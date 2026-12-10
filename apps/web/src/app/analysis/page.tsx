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
  listAnalyses,
  type AnalysisJob,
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

function AnalysisContent() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const searchParams = useSearchParams();
  const initialSymbol = (searchParams.get("symbol") ?? "")
    .trim()
    .toUpperCase();
  const [symbol, setSymbol] = useState(
    SYMBOL_PATTERN.test(initialSymbol) ? initialSymbol : "",
  );
  const autoRanRef = useRef(false);
  const [submitting, setSubmitting] = useState(() => SYMBOL_PATTERN.test(initialSymbol));
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<AnalysisJob[]>([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const historyLoading = !historyLoaded;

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

  async function openHistoryJob(jobId: string) {
    setError(null);
    try {
      const response = await getAnalysis(jobId);
      setJob(response);
      if (response.symbol) setSymbol(response.symbol);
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

  async function runAnalysis(normalized: string) {
    setError(null);
    setJob(null);
    setSubmitting(true);
    await submitAnalysis(normalized);
  }

  async function submitAnalysis(normalized: string) {
    try {
      const response = await createAnalysis(normalized);
      setJob(response);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  useEffect(() => {
    if (!ready || autoRanRef.current) return;
    if (!SYMBOL_PATTERN.test(initialSymbol)) return;
    autoRanRef.current = true;
    void submitAnalysis(initialSymbol);
    // Chỉ chạy một lần khi mở trang với mã trên URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, initialSymbol]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = symbol.trim().toUpperCase();
    if (!SYMBOL_PATTERN.test(normalized)) {
      setError(t("ma_chung_khoan_khong_hop_le"));
      return;
    }
    await runAnalysis(normalized);
  }

  const failed = job !== null && isFailedAnalysisStatus(job.status);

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
          <button type="submit" disabled={submitting} className="btn-secondary">
            {submitting ? t("dang_gui_yeu_cau") : t("chon_ma")}
          </button>
        </form>
      }
    >
      <div className="flex flex-col gap-6">

        {error ? <ErrorNotice message={error} /> : null}

        {job ? (
          <section className="flex flex-col gap-4" aria-live="polite">
            {!isTerminalAnalysisStatus(job.status) ? (
              <div className="panel motion-pop p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="flex items-center gap-2.5 font-medium">
                    <span className="live-dot" aria-hidden="true" />
                    {t("dang_phan_tich_ma", { symbol: job.symbol ?? "" })}
                  </p>
                  <span className="text-sm text-[var(--muted)]">{analysisStatusLabel(job.status)}</span>
                </div>
                <div className="progress-track mt-4" aria-hidden="true">
                  <span />
                </div>
                <p className="mt-3 text-sm text-[var(--muted)]">{t("dang_phan_tich_hint")}</p>
              </div>
            ) : null}

            {failed && (job.error_code || job.error_detail) ? (
              <ErrorNotice
                message={analysisJobErrorMessage(
                  job.error_code,
                  job.error_detail,
                )}
              />
            ) : null}

            {job.report != null ? <QuantReport report={job.report} /> : null}
          </section>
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
                            onClick={() => void openHistoryJob(item.job_id as string)}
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
