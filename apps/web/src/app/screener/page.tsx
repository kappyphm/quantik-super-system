"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import {
  ApiError,
  errorMessage,
  getLatestScreening,
  getScreeningBoard,
  getScreeningResults,
  type ScreeningRow,
  type ScreeningRunHeader,
} from "@/lib/api";
import { useT, type Translate } from "@/lib/i18n";
import { formatDateTime, joinReasons, summarizeRecord } from "@/lib/format";

function groups(t: Translate) {
  return [
    { value: "overall", label: t("Tổng thể", "Overall") },
    { value: "distribution", label: t("Phân phối", "Distribution") },
    { value: "strong", label: t("Mạnh", "Strong") },
    { value: "accumulation", label: t("Tích luỹ", "Accumulation") },
    { value: "all", label: t("Tất cả", "All") },
  ];
}

function isQuotaError(err: unknown): boolean {
  return err instanceof ApiError && err.code === "SCREENING_QUOTA_EXCEEDED";
}

export default function ScreenerPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const [activated, setActivated] = useState(false);
  const [checkingLatest, setCheckingLatest] = useState(true);
  const [group, setGroup] = useState("overall");
  const [header, setHeader] = useState<ScreeningRunHeader | null>(null);
  const [rows, setRows] = useState<ScreeningRow[]>([]);
  const [noRun, setNoRun] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [quotaExhausted, setQuotaExhausted] = useState(false);
  const [selected, setSelected] = useState<ScreeningRow | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    (async () => {
      try {
        const latest = await getLatestScreening("ALL");
        if (cancelled) return;
        if (!latest.run) {
          setNoRun(true);
          return;
        }
        if (latest.unlocked || latest.run.unlocked) {
          setActivated(true);
          setLoading(true);
        }
      } catch (err) {
        if (cancelled) return;
        if (!redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      } finally {
        if (!cancelled) setCheckingLatest(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ready, router]);

  useEffect(() => {
    if (!ready || !activated) return;
    let cancelled = false;
    (async () => {
      try {
        const latest = await getLatestScreening("ALL");
        if (cancelled) return;
        if (!latest.run) {
          setNoRun(true);
          setHeader(null);
          setRows([]);
          return;
        }
        const data =
          group === "overall"
            ? await getScreeningBoard(latest.run.run_id)
            : await getScreeningResults(latest.run.run_id, group);
        if (cancelled) return;
        setNoRun(false);
        setQuotaExhausted(false);
        setHeader(data.header);
        setRows(data.rows);
      } catch (err) {
        if (cancelled) return;
        if (isQuotaError(err)) {
          setQuotaExhausted(true);
          return;
        }
        if (!redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ready, activated, group, router]);

  function onGroupChange(value: string) {
    setGroup(value);
    setLoading(true);
    setError(null);
    setSelected(null);
  }

  if (!ready) {
    return (
      <AppShell title={t("Quét toàn sàn", "Market screener")}>
        <LoginRequired />
      </AppShell>
    );
  }

  if (!activated) {
    return (
      <AppShell title={t("Quét toàn sàn", "Market screener")}>
        <div className="flex flex-col gap-6">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {t("Hai bảng xếp hạng theo bản quét gần nhất đã công bố.", "Two rankings from the latest published scan.")}
          </p>
          {checkingLatest ? <p>{t("Đang tải...", "Loading...")}</p> : null}
          {!checkingLatest && noRun ? (
            <p>{t("Chưa có phiên quét nào được công bố.", "No scan has been published yet.")}</p>
          ) : null}
          {error ? <ErrorNotice message={error} /> : null}
          {!checkingLatest && !noRun ? (
          <section className="rounded-lg border border-zinc-200 p-6 dark:border-zinc-800">
            <p className="text-xs font-semibold tracking-wide text-orange-600">
              {t("PHÂN TÍCH TOÀN THỊ TRƯỜNG", "WHOLE-MARKET ANALYSIS")}
            </p>
            <h2 className="mt-2 text-2xl font-semibold">
              {t("Khai mở góc nhìn toàn sàn.", "Unlock the whole-market view.")}
            </h2>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              {t(
                "Khám phá các mã nổi bật, các mã cần thận trọng và các chỉ số đánh giá.",
                "Explore standout tickers, tickers to watch carefully and their scoring metrics.",
              )}
            </p>
            <button
              type="button"
              onClick={() => {
                setActivated(true);
                setLoading(true);
              }}
              className="mt-4 rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("Kích hoạt kết quả", "Activate results")}
            </button>
          </section>
          ) : null}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title={t("Quét toàn sàn", "Market screener")}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          {t("Hai bảng xếp hạng theo bản quét gần nhất đã công bố.", "Two rankings from the latest published scan.")}
        </p>

        <div className="flex flex-wrap items-center gap-2">
          {groups(t).map((item) => (
            <button
              key={item.value}
              type="button"
              onClick={() => onGroupChange(item.value)}
              className={
                group === item.value
                  ? "rounded bg-orange-500 px-3 py-1.5 text-sm font-medium text-white"
                  : "rounded border border-zinc-300 px-3 py-1.5 text-sm dark:border-zinc-700"
              }
            >
              {item.label}
            </button>
          ))}
        </div>

        {quotaExhausted ? (
          <section className="rounded-lg border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950">
            <h2 className="font-semibold">{t("Bạn đã dùng hết lượt quét lọc hôm nay.", "You have used all of today's screener views.")}</h2>
            <p className="mt-1 text-sm">
              {t("Nâng cấp gói để xem thêm kết quả quét toàn sàn.", "Upgrade your plan to see more screener results.")}
            </p>
            <Link
              href="/plans"
              className="mt-3 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("Xem các gói phân tích", "View analysis plans")}
            </Link>
          </section>
        ) : null}

        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>{t("Đang tải...", "Loading...")}</p> : null}
        {!loading && noRun ? <p>{t("Chưa có phiên quét nào được công bố.", "No scan has been published yet.")}</p> : null}

        {!loading && header ? (
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {t("Phiên dữ liệu", "Data session")}: {header.data_session ?? "-"} ·{" "}
            {t("Phiên mục tiêu", "Target session")}: {header.target_session ?? "-"} ·{" "}
            {header.eligible_count}/{header.symbol_count} {t("mã đạt điều kiện", "tickers eligible")} ·{" "}
            {t("Trạng thái", "Status")}: {header.status} · {t("Cập nhật", "Updated")}:{" "}
            {formatDateTime(header.latest_attempt)}
          </p>
        ) : null}

        {!loading && header && header.stale_sessions > 0 ? (
          <p className="text-sm text-amber-600 dark:text-amber-400">
            {t(
              `Dữ liệu đang chậm ${header.stale_sessions} phiên so với phiên mục tiêu ${header.expected_session ?? "-"}.`,
              `Data is ${header.stale_sessions} session(s) behind the target session ${header.expected_session ?? "-"}.`,
            )}
          </p>
        ) : null}

        {!loading && !noRun && header && rows.length === 0 && !quotaExhausted ? (
          <p>{t("Phiên quét này chưa có kết quả.", "This scan has no results yet.")}</p>
        ) : null}

        {!loading && rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                  <th className="px-2 py-2 font-medium">{t("Hạng", "Rank")}</th>
                  <th className="px-2 py-2 font-medium">{t("Mã", "Ticker")}</th>
                  <th className="px-2 py-2 font-medium">{t("Điểm tổng", "Total score")}</th>
                  <th className="px-2 py-2 font-medium">{t("Đánh giá", "Assessment")}</th>
                  <th className="px-2 py-2 font-medium">{t("Giá", "Price")}</th>
                  <th className="px-2 py-2 font-medium">{t("Đạt điều kiện cứng", "Passes hard filters")}</th>
                  <th className="px-2 py-2 font-medium">{t("Lý do loại", "Rejection reasons")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.symbol}
                    onClick={() => setSelected(row)}
                    className="cursor-pointer border-b border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
                  >
                    <td className="px-2 py-2">
                      {group === "distribution"
                        ? (row.rank_distribution ?? "-")
                        : (row.rank_overall ?? "-")}
                    </td>
                    <td className="px-2 py-2 font-medium">{row.symbol}</td>
                    <td className="px-2 py-2">{row.overall_score}</td>
                    <td className="px-2 py-2">{row.assessment}</td>
                    <td className="px-2 py-2">{summarizeRecord(row.price_summary)}</td>
                    <td className="px-2 py-2">{row.hard_pass ? t("Có", "Yes") : t("Không", "No")}</td>
                    <td className="px-2 py-2">{joinReasons(row.rejection_reasons)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {selected ? (
          <section className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{selected.symbol} · {t("Chi tiết screening", "Screening details")}</h2>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="text-sm underline"
              >
                {t("Đóng", "Close")}
              </button>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
              <div>
                <dt className="text-zinc-500">{t("Điểm tổng", "Total score")}</dt>
                <dd>{selected.overall_score}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Đánh giá", "Assessment")}</dt>
                <dd>{selected.assessment}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Hạng tổng thể", "Overall rank")}</dt>
                <dd>{selected.rank_overall ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Hạng phân phối", "Distribution rank")}</dt>
                <dd>{selected.rank_distribution ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Đạt điều kiện cứng", "Passes hard filters")}</dt>
                <dd>{selected.hard_pass ? t("Có", "Yes") : t("Không", "No")}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Giá", "Price")}</dt>
                <dd>{summarizeRecord(selected.price_summary)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Bối cảnh khối lượng", "Volume context")}</dt>
                <dd>{summarizeRecord(selected.volume_context)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("Lý do loại", "Rejection reasons")}</dt>
                <dd>{joinReasons(selected.rejection_reasons) || "-"}</dd>
              </div>
            </dl>
            <Link
              href={`/analysis?symbol=${encodeURIComponent(selected.symbol)}`}
              className="mt-4 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("Mở Quant để phân tích chuyên sâu", "Open Quant for in-depth analysis")}
            </Link>
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}
