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
import { currentLocale, numberLocale, useT, type DictionaryKey, type Translate } from "@/lib/i18n";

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
  map: Record<string, DictionaryKey>,
  key: string,
  t: Translate,
): string {
  const keyOrLabel = map[key];
  return keyOrLabel ? t(keyOrLabel) : key;
}

function fmtNum(value: number | null | undefined, digits = 2): string {
  if (value == null || Number.isNaN(value)) return "-";
  return value.toLocaleString(numberLocale(currentLocale()), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

const ACTION_LABELS: Record<string, DictionaryKey> = {
  BUY_NOW: "lbl_mua_ngay",
  WATCH: "lbl_theo_doi",
  AVOID: "lbl_tranh",
};

const TIMING_LABELS: Record<string, DictionaryKey> = {
  READY: "lbl_san_sang",
  WATCH: "lbl_cho_them",
  BLOCKED: "lbl_bi_chan",
};

const MODULE_LABELS: Record<string, DictionaryKey> = {
  dist: "lbl_phan_phoi_loi_suat",
  stats: "lbl_thong_ke_loi_suat",
  vol: "lbl_bien_dong",
  ac: "lbl_tu_tuong_quan",
  arima: "lbl_arima_ar",
  garch: "lbl_garch_1_1",
  hmm: "lbl_che_do_hmm",
  alpha: "lbl_alpha_so_chi_so",
  sr: "lbl_ho_tro_khang_cu",
  trend: "lbl_xu_huong",
  flow: "lbl_dong_tien_cmf",
  momentum_alpha: "lbl_dong_luong",
  hurst: "lbl_hurst",
  mean_reversion: "lbl_hoi_quy_trung_binh",
};

const RADAR_LABELS: Record<string, DictionaryKey> = {
  distribution: "phan_phoi",
  arima: "lbl_arima",
  garch: "lbl_garch",
  context: "lbl_boi_canh_chi_so",
  directional_alpha: "lbl_alpha_huong",
  simulation_risk: "lbl_rui_ro_mo_phong",
  trade_plan: "ke_hoach_giao_dich",
};

const GROUP_LABELS: Record<string, DictionaryKey> = {
  strong: "lbl_manh",
  accumulation: "lbl_tich_luy",
  distribution: "lbl_phan_phoi",
};

function moduleSummary(mod: DeepModule, t: Translate): string {
  if (mod.available === false) return `${t("khong_kha_dung")}: ${mod.reason ?? "-"}`;
  const picks: [string, DictionaryKey][] = [
    ["sharpe", "lbl_sharpe"],
    ["cmf_20", "lbl_cmf20"],
    ["state", "lbl_trang_thai"],
    ["regime", "lbl_che_do"],
    ["score", "lbl_diem"],
    ["alpha_composite", "lbl_alpha"],
    ["conditional_vol_annualized", "lbl_vol_garch_nam"],
    ["next_return_forecast", "lbl_du_bao_1_phien"],
    ["efficiency_ratio_20", "lbl_er20"],
    ["support", "lbl_ho_tro"],
    ["resistance", "lbl_khang_cu"],
    ["is_gaussian", "lbl_chuan"],
    ["vol_ratio", "lbl_ty_le_vol"],
  ];
  const parts: string[] = [];
  for (const [key, dictKey] of picks) {
    const name = t(dictKey);
    const value = mod[key];
    if (value === undefined || value === null) continue;
    parts.push(`${name}: ${typeof value === "number" ? fmtNum(value, 4) : String(value)}`);
    if (parts.length >= 2) break;
  }
  return parts.length > 0 ? parts.join(" · ") : t("da_tinh");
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
        <h3 className="text-base font-semibold">{t("tong_quan")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">{t("diem_cuoi")}</dt>
            <dd>{fmtNum(final?.score ?? report.final_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("xep_hang")}</dt>
            <dd>{final?.rank ?? report.rank ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("hanh_dong")}</dt>
            <dd>{action ? label(ACTION_LABELS, action, t) : "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("du_bao_10_phien")}</dt>
            <dd>{fmtPct(agreement?.forecast_ret ?? report.forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("du_bao_rong_sau_chi_phi")}</dt>
            <dd>{fmtPct(agreement?.net_forecast_ret ?? report.net_forecast_ret)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("thoi_diem")}</dt>
            <dd>
              {agreement?.timing
                ? label(TIMING_LABELS, agreement.timing, t)
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("phien_du_lieu")}</dt>
            <dd>{report.last_session ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("so_phien")}</dt>
            <dd>{report.bars_count ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("che_do_vnindex")}</dt>
            <dd>{deep.index_regime?.regime ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("chat_luong_du_lieu")}</dt>
            <dd>
              {fmtNum(deep.data_quality?.score)} ({deep.data_quality?.status ?? "-"})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("thanh_khoan_hang")}</dt>
            <dd>{deep.liquidity?.tier ?? "-"}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("chi_phi_vong")}</dt>
            <dd>{fmtNum(deep.cost?.roundtrip_bps)} bps</dd>
          </div>
        </dl>
        {deep.action?.reason_codes && deep.action.reason_codes.length > 0 ? (
          <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
            {t("ma_ly_do")}: {deep.action.reason_codes.join(", ")}
          </p>
        ) : null}
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("ke_hoach_giao_dich")}</h3>
        {plan?.valid ? null : (
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            {t("ke_hoach_chua_hop_le")}{plan?.reason ? `: ${plan.reason}` : ""}.
          </p>
        )}
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex gap-2">
            <dt className="font-medium">{t("gia_vao")}</dt>
            <dd>{fmtNum(plan?.entry, 0)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("dung_lo")}</dt>
            <dd>
              {fmtNum(plan?.stop_loss, 0)} ({fmtPct(plan?.stop_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("chot_loi")}</dt>
            <dd>
              {fmtNum(plan?.take_profit, 0)} ({fmtPct(plan?.target_pct)})
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("ty_le_lai_lo")}</dt>
            <dd>{fmtNum(plan?.reward_risk)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("khoi_luong")}</dt>
            <dd>
              {plan?.quantity_shares != null
                ? `${plan.quantity_shares.toLocaleString(numberLocale(currentLocale()))} ${t("co_phieu")}`
                : "-"}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("gia_tri_vi_the")}</dt>
            <dd>{formatVnd(plan?.position_value_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("rui_ro_toi_da")}</dt>
            <dd>{formatVnd(plan?.risk_vnd)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">ATR(14):</dt>
            <dd>{fmtNum(plan?.atr14, 0)}</dd>
          </div>
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("mo_phong_rui_ro_10_phien")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">{t("xac_suat_tang")}</dt>
            <dd>{fmtPct(sim?.prob_up, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("xac_suat_lo_tren_3")}</dt>
            <dd>{fmtPct(sim?.lock_risk_prob_loss_gt_3pct, 1)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("loi_suat_phan_vi_5")}</dt>
            <dd>{fmtPct(sim?.return_p05)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("loi_suat_trung_vi")}</dt>
            <dd>{fmtPct(sim?.return_p50)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("loi_suat_phan_vi_95")}</dt>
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
        <h3 className="text-base font-semibold">{t("cham_diem_21_tieu_chi")}</h3>
        <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="font-medium">{t("diem_tong")}</dt>
            <dd>{fmtNum(report.scoring?.overall_score)}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-medium">{t("danh_gia")}</dt>
            <dd>{report.scoring?.assessment ?? "-"}</dd>
          </div>
          {Object.entries(groups).map(([group, summary]) => (
            <div key={group} className="flex gap-2">
              <dt className="font-medium">{label(GROUP_LABELS, group, t)}:</dt>
              <dd>
                {fmtNum(summary.score)} ({summary.true_count ?? "-"}/7 {t("dat")})
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="panel p-5">
        <h3 className="text-base font-semibold">{t("module_thanh_phan")}</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-zinc-200 text-left dark:border-zinc-800">
                <th className="py-2 pr-3 font-medium">Module</th>
                <th className="py-2 font-medium">{t("ket_qua")}</th>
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
            {t("thanh_phan_loi")}:{" "}
            {Object.entries(errors)
              .map(([name, reason]) => `${label(MODULE_LABELS, name, t)} (${reason})`)
              .join(", ")}
          </p>
        ) : null}
      </section>

      <details className="panel p-4">
        <summary className="cursor-pointer text-sm font-medium">{t("du_lieu_bao_cao_json")}</summary>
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
      setError(t("ma_chung_khoan_khong_hop_le"));
      return;
    }
    await runAnalysis(normalized);
  }

  const failed = job !== null && isFailedAnalysisStatus(job.status);

  if (!ready) {
    return (
      <AppShell title={t("phan_tich_2")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("phan_tich_2")}>
      <PageHeading
        title={t("phan_tich_quant")}
        description={t("hieu_tin_hieu_xem_cac_kich_ban_va_biet_nhung_rui")}
      >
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
            className="min-h-[42px] w-32 rounded border border-[var(--border)] bg-[var(--surface)] px-3 uppercase"
          />
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? t("dang_gui_yeu_cau") : t("chon_ma")}
          </button>
        </form>
      </PageHeading>
      <div className="flex flex-col gap-6">

        {error ? <ErrorNotice message={error} /> : null}

        {job ? (
          <section className="flex flex-col gap-4">
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">{t("ma")}</dt>
                <dd>{job.symbol ?? "-"}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("trang_thai_2")}</dt>
                <dd>{analysisStatusLabel(job.status)}</dd>
              </div>
              {job.job_id ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("ma_yeu_cau")}</dt>
                  <dd>{job.job_id}</dd>
                </div>
              ) : null}
              {job.created_at ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("thoi_gian_tao")}</dt>
                  <dd>{formatDateTime(job.created_at)}</dd>
                </div>
              ) : null}
            </dl>

            {!isTerminalAnalysisStatus(job.status) ? (
              <p className="text-sm text-zinc-600 dark:text-zinc-400">
                {t("dang_cho_ket_qua")}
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
                <h2 className="text-lg font-semibold">{t("bao_cao")}</h2>
                <ReportView report={job.report} />
              </div>
            ) : null}
          </section>
        ) : null}

        <Panel title={t("lich_su_phan_tich")}>
          {historyLoading ? (
            <p className="px-[22px] py-4 text-sm text-[var(--muted)]">{t("dang_tai")}</p>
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
