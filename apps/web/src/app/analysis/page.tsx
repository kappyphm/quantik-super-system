"use client";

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
  PageHeading,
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
  type AnalysisReport,
  type DeepModule,
} from "@/lib/api";
import {
  analysisStatusLabel,
  formatDateTime,
  formatVnd,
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

function fmtPct(value: number | null | undefined, digits = 2): string {
  if (value == null || Number.isNaN(value)) return "-";
  return `${(value * 100).toFixed(digits)}%`;
}

function fmtNum(value: number | null | undefined, digits = 2): string {
  if (value == null || Number.isNaN(value)) return "-";
  return value.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

const ACTION_LABELS: Record<string, string> = {
  BUY_NOW: "Mua ngay",
  WATCH: "Theo dõi",
  AVOID: "Tránh",
};

const TIMING_LABELS: Record<string, string> = {
  READY: "Sẵn sàng",
  WATCH: "Chờ thêm",
  BLOCKED: "Bị chặn",
};

const MODULE_LABELS: Record<string, string> = {
  dist: "Phân phối lợi suất",
  stats: "Thống kê lợi suất",
  vol: "Biến động",
  ac: "Tự tương quan",
  arima: "ARIMA (AR)",
  garch: "GARCH(1,1)",
  hmm: "Chế độ HMM",
  alpha: "Alpha so chỉ số",
  sr: "Hỗ trợ / kháng cự",
  trend: "Xu hướng",
  flow: "Dòng tiền (CMF)",
  momentum_alpha: "Động lượng",
  hurst: "Hurst",
  mean_reversion: "Hồi quy trung bình",
};

const RADAR_LABELS: Record<string, string> = {
  distribution: "Phân phối",
  arima: "ARIMA",
  garch: "GARCH",
  context: "Bối cảnh chỉ số",
  directional_alpha: "Alpha hướng",
  simulation_risk: "Rủi ro mô phỏng",
  trade_plan: "Kế hoạch giao dịch",
};

const GROUP_LABELS: Record<string, string> = {
  strong: "MẠNH",
  accumulation: "TÍCH LŨY",
  distribution: "PHÂN PHỐI",
};

function moduleSummary(mod: DeepModule): string {
  if (mod.available === false) return `Không khả dụng: ${mod.reason ?? "-"}`;
  const picks: [string, string][] = [
    ["sharpe", "Sharpe"],
    ["cmf_20", "CMF20"],
    ["state", "Trạng thái"],
    ["regime", "Chế độ"],
    ["score", "Điểm"],
    ["alpha_composite", "Alpha"],
    ["conditional_vol_annualized", "Vol GARCH/năm"],
    ["next_return_forecast", "Dự báo 1 phiên"],
    ["efficiency_ratio_20", "ER20"],
    ["support", "Hỗ trợ"],
    ["resistance", "Kháng cự"],
    ["is_gaussian", "Chuẩn"],
    ["vol_ratio", "Tỷ lệ vol"],
  ];
  const parts: string[] = [];
  for (const [key, label] of picks) {
    const value = mod[key];
    if (value === undefined || value === null) continue;
    parts.push(`${label}: ${typeof value === "number" ? fmtNum(value, 4) : String(value)}`);
    if (parts.length >= 2) break;
  }
  return parts.length > 0 ? parts.join(" · ") : "Đã tính";
}

function DeepReportView({ report }: { report: AnalysisReport }) {
  const deep = report.deep;
  if (!deep) return <LegacyReportView report={report} />;
  const final = deep.final_score;
  const agreement = deep.agreement;
  const plan = deep.trade_plan;
  const sim = deep.simulation_risk;
  const radar = deep.radar ?? {};
  const modules = deep.modules ?? {};
  const errors = deep.component_errors ?? {};
  const groups = report.scoring?.groups ?? {};
  const action = deep.action?.action ?? report.action;

  return (
    <div className="flex flex-col gap-6">
      <section className="panel p-5">
        <h3 className="text-base font-semibold">Tổng quan</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">Điểm cuối:</dt>
            <dd>{fmtNum(final?.score ?? report.final_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Xếp hạng:</dt>
            <dd>{final?.rank ?? report.rank ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Hành động:</dt>
            <dd>{action ? (ACTION_LABELS[action] ?? action) : "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Dự báo 10 phiên:</dt>
            <dd>{fmtPct(agreement?.forecast_ret ?? report.forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Dự báo ròng sau chi phí:</dt>
            <dd>{fmtPct(agreement?.net_forecast_ret ?? report.net_forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Thời điểm:</dt>
            <dd>
              {agreement?.timing
                ? (TIMING_LABELS[agreement.timing] ?? agreement.timing)
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Phiên dữ liệu:</dt>
            <dd>{report.last_session ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Số phiên:</dt>
            <dd>{report.bars_count ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Chế độ VNINDEX:</dt>
            <dd>{deep.index_regime?.regime ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Chất lượng dữ liệu:</dt>
            <dd>
              {fmtNum(deep.data_quality?.score)} ({deep.data_quality?.status ?? "-"})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Thanh khoản (hạng):</dt>
            <dd>{deep.liquidity?.tier ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Chi phí vòng:</dt>
            <dd>{fmtNum(deep.cost?.roundtrip_bps)} bps</dd>
          </div>
        </dl>
        {deep.action?.reason_codes && deep.action.reason_codes.length > 0 ? (
          <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
            Mã lý do: {deep.action.reason_codes.join(", ")}
          </p>
        ) : null}
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">Kế hoạch giao dịch</h3>
        {plan?.valid ? null : (
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            Kế hoạch chưa hợp lệ{plan?.reason ? `: ${plan.reason}` : ""}.
          </p>
        )}
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">Giá vào:</dt>
            <dd>{fmtNum(plan?.entry, 0)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Dừng lỗ:</dt>
            <dd>
              {fmtNum(plan?.stop_loss, 0)} ({fmtPct(plan?.stop_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Chốt lời:</dt>
            <dd>
              {fmtNum(plan?.take_profit, 0)} ({fmtPct(plan?.target_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Tỷ lệ lãi/lỗ:</dt>
            <dd>{fmtNum(plan?.reward_risk)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Khối lượng:</dt>
            <dd>
              {plan?.quantity_shares != null
                ? `${plan.quantity_shares.toLocaleString("vi-VN")} cổ phiếu`
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Giá trị vị thế:</dt>
            <dd>{formatVnd(plan?.position_value_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Rủi ro tối đa:</dt>
            <dd>{formatVnd(plan?.risk_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">ATR(14):</dt>
            <dd>{fmtNum(plan?.atr14, 0)}</dd>
          </div>
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">Mô phỏng rủi ro 10 phiên</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">Xác suất tăng:</dt>
            <dd>{fmtPct(sim?.prob_up, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Xác suất lỗ trên 3%:</dt>
            <dd>{fmtPct(sim?.lock_risk_prob_loss_gt_3pct, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Lợi suất phân vị 5%:</dt>
            <dd>{fmtPct(sim?.return_p05)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Lợi suất trung vị:</dt>
            <dd>{fmtPct(sim?.return_p50)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Lợi suất phân vị 95%:</dt>
            <dd>{fmtPct(sim?.return_p95)}</dd>
          </div>
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">Radar</h3>
        <div className="mt-3 flex flex-col gap-2">
          {Object.keys(RADAR_LABELS).map((axis) => {
            const raw = radar[axis];
            const value = typeof raw === "number" ? raw : null;
            return (
              <div key={axis} className="flex items-center gap-3 text-sm">
                <span className="w-44 shrink-0">{RADAR_LABELS[axis]}</span>
                <span className="h-2 flex-1 rounded bg-zinc-200 dark:bg-zinc-800">
                  <span
                    className="block h-2 rounded bg-[var(--accent)]"
                    style={{ width: `${Math.max(0, Math.min(100, value ?? 0))}%` }}
                  />
                </span>
                <span className="w-14 text-right">{fmtNum(value, 1)}</span>
              </div>
            );
          })}
        </div>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">Chấm điểm 21 tiêu chí</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">Điểm tổng:</dt>
            <dd>{fmtNum(report.scoring?.overall_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">Đánh giá:</dt>
            <dd>{report.scoring?.assessment ?? "-"}</dd>
          </div>
          {Object.entries(groups).map(([group, summary]) => (
            <div key={group} className="flex gap-2">
              <dt className="font-medium">{GROUP_LABELS[group] ?? group}:</dt>
              <dd>
                {fmtNum(summary.score)} ({summary.true_count ?? "-"}/7 đạt)
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">Module thành phần</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-zinc-200 text-left dark:border-zinc-800">
                <th className="py-2 pr-3 font-medium">Module</th>
                <th className="py-2 font-medium">Kết quả</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(modules).map(([name, mod]) => (
                <tr key={name} className="border-b border-zinc-100 dark:border-zinc-900">
                  <td className="py-2 pr-3 font-medium">{MODULE_LABELS[name] ?? name}</td>
                  <td className="py-2">{moduleSummary(mod)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {Object.keys(errors).length > 0 ? (
          <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
            Thành phần lỗi:{" "}
            {Object.entries(errors)
              .map(([name, reason]) => `${MODULE_LABELS[name] ?? name} (${reason})`)
              .join(", ")}
          </p>
        ) : null}
      </section>

      <details className="panel p-4">
        <summary className="cursor-pointer text-sm font-medium">Dữ liệu báo cáo (JSON)</summary>
        <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify(report, null, 2)}</pre>
      </details>
    </div>
  );
}

function LegacyReportView({ report }: { report: AnalysisReport }) {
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
          className="panel p-4"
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

function ReportView({ report }: { report: AnalysisReport }) {
  return <DeepReportView report={report} />;
}

function AnalysisContent() {
  const router = useRouter();
  const ready = useRequireAuth();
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
      setError("Mã chứng khoán không hợp lệ.");
      return;
    }
    await runAnalysis(normalized);
  }

  const failed = job !== null && isFailedAnalysisStatus(job.status);

  if (!ready) {
    return (
      <AppShell title="Phân tích">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title="Phân tích">
      <PageHeading
        title="Phân tích Quant"
        description="Hiểu tín hiệu, xem các kịch bản và biết những rủi ro cần theo dõi."
      >
        <form onSubmit={onSubmit} className="flex items-center gap-2.5">
          <input
            id="analysis-symbol"
            type="text"
            aria-label="Mã chứng khoán"
            placeholder="FPT"
            value={symbol}
            onChange={(event) => setSymbol(event.target.value.toUpperCase())}
            required
            autoComplete="off"
            className="min-h-[42px] w-32 rounded border border-[var(--border)] bg-[var(--surface)] px-3 uppercase"
          />
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? "Đang gửi yêu cầu..." : "Chọn mã"}
          </button>
        </form>
      </PageHeading>
      <div className="flex flex-col gap-6">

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
                message={analysisJobErrorMessage(
                  job.error_code,
                  job.error_detail,
                )}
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

        <Panel title="Lịch sử phân tích">
          {historyLoading ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">Đang tải...</p>
          ) : history.length === 0 ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">
              Chưa có yêu cầu phân tích nào.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-left">
                    <th className="px-[22px] py-3 font-medium">Mã</th>
                    <th className="py-3 font-medium">Trạng thái</th>
                    <th className="py-3 font-medium">Thời gian tạo</th>
                    <th className="py-3 pr-[22px] font-medium">Báo cáo</th>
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
                            Xem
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

export default function AnalysisPage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto w-full max-w-5xl px-4 py-8">
          <p>Đang tải...</p>
        </main>
      }
    >
      <AnalysisContent />
    </Suspense>
  );
}
