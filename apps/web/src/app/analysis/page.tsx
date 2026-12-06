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
import { useT, type Translate } from "@/lib/i18n";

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

function label(
  map: Record<string, [string, string]>,
  key: string,
  t: Translate,
): string {
  const pair = map[key];
  return pair ? t(pair[0], pair[1]) : key;
}

function fmtNum(value: number | null | undefined, digits = 2): string {
  if (value == null || Number.isNaN(value)) return "-";
  return value.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

const ACTION_LABELS: Record<string, [string, string]> = {
  BUY_NOW: ["Mua ngay", "Buy now"],
  WATCH: ["Theo dõi", "Watch"],
  AVOID: ["Tránh", "Avoid"],
};

const TIMING_LABELS: Record<string, [string, string]> = {
  READY: ["Sẵn sàng", "Ready"],
  WATCH: ["Chờ thêm", "Wait"],
  BLOCKED: ["Bị chặn", "Blocked"],
};

const MODULE_LABELS: Record<string, [string, string]> = {
  dist: ["Phân phối lợi suất", "Return distribution"],
  stats: ["Thống kê lợi suất", "Return statistics"],
  vol: ["Biến động", "Volatility"],
  ac: ["Tự tương quan", "Autocorrelation"],
  arima: ["ARIMA (AR)", "ARIMA (AR)"],
  garch: ["GARCH(1,1)", "GARCH(1,1)"],
  hmm: ["Chế độ HMM", "HMM regime"],
  alpha: ["Alpha so chỉ số", "Alpha vs index"],
  sr: ["Hỗ trợ / kháng cự", "Support / resistance"],
  trend: ["Xu hướng", "Trend"],
  flow: ["Dòng tiền (CMF)", "Money flow (CMF)"],
  momentum_alpha: ["Động lượng", "Momentum"],
  hurst: ["Hurst", "Hurst"],
  mean_reversion: ["Hồi quy trung bình", "Mean reversion"],
};

const RADAR_LABELS: Record<string, [string, string]> = {
  distribution: ["Phân phối", "Distribution"],
  arima: ["ARIMA", "ARIMA"],
  garch: ["GARCH", "GARCH"],
  context: ["Bối cảnh chỉ số", "Index context"],
  directional_alpha: ["Alpha hướng", "Directional alpha"],
  simulation_risk: ["Rủi ro mô phỏng", "Simulated risk"],
  trade_plan: ["Kế hoạch giao dịch", "Trade plan"],
};

const GROUP_LABELS: Record<string, [string, string]> = {
  strong: ["MẠNH", "STRONG"],
  accumulation: ["TÍCH LŨY", "ACCUMULATION"],
  distribution: ["PHÂN PHỐI", "DISTRIBUTION"],
};

function moduleSummary(mod: DeepModule, t: Translate): string {
  if (mod.available === false) return `${t("Không khả dụng", "Unavailable")}: ${mod.reason ?? "-"}`;
  const picks: [string, string, string][] = [
    ["sharpe", "Sharpe", "Sharpe"],
    ["cmf_20", "CMF20", "CMF20"],
    ["state", "Trạng thái", "State"],
    ["regime", "Chế độ", "Regime"],
    ["score", "Điểm", "Score"],
    ["alpha_composite", "Alpha", "Alpha"],
    ["conditional_vol_annualized", "Vol GARCH/năm", "GARCH vol/yr"],
    ["next_return_forecast", "Dự báo 1 phiên", "1-session forecast"],
    ["efficiency_ratio_20", "ER20", "ER20"],
    ["support", "Hỗ trợ", "Support"],
    ["resistance", "Kháng cự", "Resistance"],
    ["is_gaussian", "Chuẩn", "Gaussian"],
    ["vol_ratio", "Tỷ lệ vol", "Vol ratio"],
  ];
  const parts: string[] = [];
  for (const [key, vi, en] of picks) {
    const name = t(vi, en);
    const value = mod[key];
    if (value === undefined || value === null) continue;
    parts.push(`${name}: ${typeof value === "number" ? fmtNum(value, 4) : String(value)}`);
    if (parts.length >= 2) break;
  }
  return parts.length > 0 ? parts.join(" · ") : t("Đã tính", "Computed");
}

function DeepReportView({ report }: { report: AnalysisReport }) {
  const t = useT();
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
        <h3 className="text-base font-semibold">{t("Tổng quan", "Overview")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">{t("Điểm cuối:", "Final score:")}</dt>
            <dd>{fmtNum(final?.score ?? report.final_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Xếp hạng:", "Grade:")}</dt>
            <dd>{final?.rank ?? report.rank ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Hành động:", "Action:")}</dt>
            <dd>{action ? label(ACTION_LABELS, action, t) : "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Dự báo 10 phiên:", "10-session forecast:")}</dt>
            <dd>{fmtPct(agreement?.forecast_ret ?? report.forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Dự báo ròng sau chi phí:", "Net forecast after costs:")}</dt>
            <dd>{fmtPct(agreement?.net_forecast_ret ?? report.net_forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Thời điểm:", "Timing:")}</dt>
            <dd>
              {agreement?.timing
                ? label(TIMING_LABELS, agreement.timing, t)
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Phiên dữ liệu:", "Data session:")}</dt>
            <dd>{report.last_session ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Số phiên:", "Sessions:")}</dt>
            <dd>{report.bars_count ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Chế độ VNINDEX:", "VNINDEX regime:")}</dt>
            <dd>{deep.index_regime?.regime ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Chất lượng dữ liệu:", "Data quality:")}</dt>
            <dd>
              {fmtNum(deep.data_quality?.score)} ({deep.data_quality?.status ?? "-"})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Thanh khoản (hạng):", "Liquidity (rank):")}</dt>
            <dd>{deep.liquidity?.tier ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Chi phí vòng:", "Round-trip cost:")}</dt>
            <dd>{fmtNum(deep.cost?.roundtrip_bps)} bps</dd>
          </div>
        </dl>
        {deep.action?.reason_codes && deep.action.reason_codes.length > 0 ? (
          <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
            {t("Mã lý do", "Reason codes")}: {deep.action.reason_codes.join(", ")}
          </p>
        ) : null}
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("Kế hoạch giao dịch", "Trade plan")}</h3>
        {plan?.valid ? null : (
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            {t("Kế hoạch chưa hợp lệ", "Plan not valid")}{plan?.reason ? `: ${plan.reason}` : ""}.
          </p>
        )}
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">{t("Giá vào:", "Entry:")}</dt>
            <dd>{fmtNum(plan?.entry, 0)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Dừng lỗ:", "Stop loss:")}</dt>
            <dd>
              {fmtNum(plan?.stop_loss, 0)} ({fmtPct(plan?.stop_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Chốt lời:", "Take profit:")}</dt>
            <dd>
              {fmtNum(plan?.take_profit, 0)} ({fmtPct(plan?.target_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Tỷ lệ lãi/lỗ:", "Reward/risk:")}</dt>
            <dd>{fmtNum(plan?.reward_risk)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Khối lượng:", "Size:")}</dt>
            <dd>
              {plan?.quantity_shares != null
                ? `${plan.quantity_shares.toLocaleString("vi-VN")} ${t("cổ phiếu", "shares")}`
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Giá trị vị thế:", "Position value:")}</dt>
            <dd>{formatVnd(plan?.position_value_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Rủi ro tối đa:", "Max risk:")}</dt>
            <dd>{formatVnd(plan?.risk_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">ATR(14):</dt>
            <dd>{fmtNum(plan?.atr14, 0)}</dd>
          </div>
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("Mô phỏng rủi ro 10 phiên", "10-session risk simulation")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">{t("Xác suất tăng:", "Probability up:")}</dt>
            <dd>{fmtPct(sim?.prob_up, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Xác suất lỗ trên 3%:", "Probability of >3% loss:")}</dt>
            <dd>{fmtPct(sim?.lock_risk_prob_loss_gt_3pct, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Lợi suất phân vị 5%:", "5th percentile return:")}</dt>
            <dd>{fmtPct(sim?.return_p05)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Lợi suất trung vị:", "Median return:")}</dt>
            <dd>{fmtPct(sim?.return_p50)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Lợi suất phân vị 95%:", "95th percentile return:")}</dt>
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
                <span className="w-44 shrink-0">{label(RADAR_LABELS, axis, t)}</span>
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
        <h3 className="text-base font-semibold">{t("Chấm điểm 21 tiêu chí", "21-criteria scoring")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">{t("Điểm tổng:", "Total score:")}</dt>
            <dd>{fmtNum(report.scoring?.overall_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("Đánh giá:", "Assessment:")}</dt>
            <dd>{report.scoring?.assessment ?? "-"}</dd>
          </div>
          {Object.entries(groups).map(([group, summary]) => (
            <div key={group} className="flex gap-2">
              <dt className="font-medium">{label(GROUP_LABELS, group, t)}:</dt>
              <dd>
                {fmtNum(summary.score)} ({summary.true_count ?? "-"}/7 {t("đạt", "passed")})
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("Module thành phần", "Component modules")}</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-zinc-200 text-left dark:border-zinc-800">
                <th className="py-2 pr-3 font-medium">Module</th>
                <th className="py-2 font-medium">{t("Kết quả", "Result")}</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(modules).map(([name, mod]) => (
                <tr key={name} className="border-b border-zinc-100 dark:border-zinc-900">
                  <td className="py-2 pr-3 font-medium">{label(MODULE_LABELS, name, t)}</td>
                  <td className="py-2">{moduleSummary(mod, t)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {Object.keys(errors).length > 0 ? (
          <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
            {t("Thành phần lỗi", "Failed components")}:{" "}
            {Object.entries(errors)
              .map(([name, reason]) => `${label(MODULE_LABELS, name, t)} (${reason})`)
              .join(", ")}
          </p>
        ) : null}
      </section>

      <details className="panel p-4">
        <summary className="cursor-pointer text-sm font-medium">{t("Dữ liệu báo cáo (JSON)", "Report data (JSON)")}</summary>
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
      setError(t("Mã chứng khoán không hợp lệ.", "Invalid ticker."));
      return;
    }
    await runAnalysis(normalized);
  }

  const failed = job !== null && isFailedAnalysisStatus(job.status);

  if (!ready) {
    return (
      <AppShell title={t("Phân tích", "Analysis")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("Phân tích", "Analysis")}>
      <PageHeading
        title={t("Phân tích Quant", "Quant analysis")}
        description={t("Hiểu tín hiệu, xem các kịch bản và biết những rủi ro cần theo dõi.", "Understand the signals, review scenarios and know which risks to watch.")}
      >
        <form onSubmit={onSubmit} className="flex items-center gap-2.5">
          <input
            id="analysis-symbol"
            type="text"
            aria-label={t("Mã chứng khoán", "Ticker")}
            placeholder="FPT"
            value={symbol}
            onChange={(event) => setSymbol(event.target.value.toUpperCase())}
            required
            autoComplete="off"
            className="min-h-[42px] w-32 rounded border border-[var(--border)] bg-[var(--surface)] px-3 uppercase"
          />
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? t("Đang gửi yêu cầu...", "Submitting...") : t("Chọn mã", "Analyze")}
          </button>
        </form>
      </PageHeading>
      <div className="flex flex-col gap-6">

        {error ? <ErrorNotice message={error} /> : null}

        {job ? (
          <section className="flex flex-col gap-4">
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">{t("Mã:", "Ticker:")}</dt>
                <dd>{job.symbol ?? "-"}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Trạng thái:", "Status:")}</dt>
                <dd>{analysisStatusLabel(job.status)}</dd>
              </div>
              {job.job_id ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("Mã yêu cầu:", "Request ID:")}</dt>
                  <dd>{job.job_id}</dd>
                </div>
              ) : null}
              {job.created_at ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("Thời gian tạo:", "Created:")}</dt>
                  <dd>{formatDateTime(job.created_at)}</dd>
                </div>
              ) : null}
            </dl>

            {!isTerminalAnalysisStatus(job.status) ? (
              <p className="text-sm text-zinc-600 dark:text-zinc-400">
                {t("Đang chờ kết quả...", "Waiting for results...")}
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
                <h2 className="text-lg font-semibold">{t("Báo cáo", "Report")}</h2>
                <ReportView report={job.report} />
              </div>
            ) : null}
          </section>
        ) : null}

        <Panel title={t("Lịch sử phân tích", "Analysis history")}>
          {historyLoading ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">{t("Đang tải...", "Loading...")}</p>
          ) : history.length === 0 ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">
              {t("Chưa có yêu cầu phân tích nào.", "No analysis requests yet.")}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-left">
                    <th className="px-[22px] py-3 font-medium">{t("Mã", "Ticker")}</th>
                    <th className="py-3 font-medium">{t("Trạng thái", "Status")}</th>
                    <th className="py-3 font-medium">{t("Thời gian tạo", "Created")}</th>
                    <th className="py-3 pr-[22px] font-medium">{t("Báo cáo", "Report")}</th>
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

function LoadingFallback() {
  const t = useT();
  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-8">
      <p>{t("Đang tải...", "Loading...")}</p>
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
