"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  useRequireAuth,
} from "@/components/app-shell";
import {
  createAnalysis,
  errorMessage,
  getAnalysis,
  type AnalysisJob,
} from "@/lib/api";
import {
  analysisStatusLabel,
  formatDateTime,
  isFailedAnalysisStatus,
  isTerminalAnalysisStatus,
} from "@/lib/format";

const SYMBOL_PATTERN = /^[A-Z0-9]{2,16}$/;
const POLL_INTERVAL_MS = 3000;

function isPrimitive(value: unknown): boolean {
  return (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  );
}

function ReportView({ report }: { report: unknown }) {
  if (report == null) return null;
  if (typeof report !== "object") {
    return <p className="text-sm">{String(report)}</p>;
  }
  const entries = Object.entries(report as Record<string, unknown>);
  const primitives = entries.filter(([, value]) => isPrimitive(value));
  const nested = entries.filter(([, value]) => !isPrimitive(value));
  return (
    <div className="flex flex-col gap-4">
      {primitives.length > 0 ? (
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          {primitives.map(([key, value]) => (
            <div key={key} className="flex gap-2">
              <dt className="font-medium">{key}:</dt>
              <dd>{value === null ? "-" : String(value)}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      {nested.map(([key, value]) => (
        <details
          key={key}
          className="rounded border border-zinc-200 p-3 dark:border-zinc-800"
        >
          <summary className="cursor-pointer text-sm font-medium">{key}</summary>
          <pre className="mt-2 overflow-x-auto text-xs">
            {JSON.stringify(value, null, 2)}
          </pre>
        </details>
      ))}
    </div>
  );
}

export default function AnalysisPage() {
  const router = useRouter();
  useRequireAuth();
  const [symbol, setSymbol] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = symbol.trim().toUpperCase();
    if (!SYMBOL_PATTERN.test(normalized)) {
      setError("Mã chứng khoán không hợp lệ.");
      return;
    }
    setError(null);
    setJob(null);
    setSubmitting(true);
    try {
      const response = await createAnalysis(normalized);
      setJob(response);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  const failed = job !== null && isFailedAnalysisStatus(job.status);

  return (
    <AppShell title="Phân tích">
      <div className="flex flex-col gap-6">
        <form
          onSubmit={onSubmit}
          className="flex max-w-md flex-col gap-3"
        >
          <label htmlFor="analysis-symbol" className="text-sm font-medium">
            Mã chứng khoán
          </label>
          <input
            id="analysis-symbol"
            type="text"
            value={symbol}
            onChange={(event) => setSymbol(event.target.value.toUpperCase())}
            required
            autoComplete="off"
            className="rounded border border-zinc-300 px-3 py-2 uppercase dark:border-zinc-700 dark:bg-zinc-900"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {submitting ? "Đang gửi yêu cầu..." : "Phân tích"}
          </button>
        </form>

        {error ? <ErrorNotice message={error} /> : null}

        {job ? (
          <section className="flex flex-col gap-4">
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">Mã:</dt>
                <dd>{job.symbol ?? "-"}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Trạng thái:</dt>
                <dd>{analysisStatusLabel(job.status)}</dd>
              </div>
              {job.job_id ? (
                <div className="flex gap-2">
                  <dt className="font-medium">Mã yêu cầu:</dt>
                  <dd>{job.job_id}</dd>
                </div>
              ) : null}
              {job.created_at ? (
                <div className="flex gap-2">
                  <dt className="font-medium">Thời gian tạo:</dt>
                  <dd>{formatDateTime(job.created_at)}</dd>
                </div>
              ) : null}
            </dl>

            {!isTerminalAnalysisStatus(job.status) ? (
              <p className="text-sm text-zinc-600 dark:text-zinc-400">
                Đang chờ kết quả...
              </p>
            ) : null}

            {failed && (job.error_code || job.error_detail) ? (
              <ErrorNotice
                message={[job.error_code, job.error_detail]
                  .filter(Boolean)
                  .join(": ")}
              />
            ) : null}

            {job.report != null ? (
              <div className="flex flex-col gap-3">
                <h2 className="text-lg font-semibold">Báo cáo</h2>
                <ReportView report={job.report} />
              </div>
            ) : null}
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}
