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
import { formatDateTime, joinReasons, summarizeRecord } from "@/lib/format";

const GROUPS = [
  { value: "overall", label: "Tổng thể" },
  { value: "distribution", label: "Phân phối" },
  { value: "strong", label: "Mạnh" },
  { value: "accumulation", label: "Tích luỹ" },
  { value: "all", label: "Tất cả" },
];

function isQuotaError(err: unknown): boolean {
  return err instanceof ApiError && err.code === "SCREENING_QUOTA_EXCEEDED";
}

export default function ScreenerPage() {
  const router = useRouter();
  const ready = useRequireAuth();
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
      <AppShell title="Quét toàn sàn">
        <LoginRequired />
      </AppShell>
    );
  }

  if (!activated) {
    return (
      <AppShell title="Quét toàn sàn">
        <div className="flex flex-col gap-6">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            Hai bảng xếp hạng theo bản quét gần nhất đã công bố.
          </p>
          {checkingLatest ? <p>Đang tải...</p> : null}
          {!checkingLatest && noRun ? (
            <p>Chưa có phiên quét nào được công bố.</p>
          ) : null}
          {error ? <ErrorNotice message={error} /> : null}
          {!checkingLatest && !noRun ? (
          <section className="rounded-lg border border-zinc-200 p-6 dark:border-zinc-800">
            <p className="text-xs font-semibold tracking-wide text-orange-600">
              PHÂN TÍCH TOÀN THỊ TRƯỜNG
            </p>
            <h2 className="mt-2 text-2xl font-semibold">
              Khai mở góc nhìn toàn sàn.
            </h2>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              Khám phá các mã nổi bật, các mã cần thận trọng và các chỉ số
              đánh giá.
            </p>
            <button
              type="button"
              onClick={() => {
                setActivated(true);
                setLoading(true);
              }}
              className="mt-4 rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              Kích hoạt kết quả
            </button>
          </section>
          ) : null}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title="Quét toàn sàn">
      <div className="flex flex-col gap-4">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Hai bảng xếp hạng theo bản quét gần nhất đã công bố.
        </p>

        <div className="flex flex-wrap items-center gap-2">
          {GROUPS.map((item) => (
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
            <h2 className="font-semibold">Bạn đã dùng hết lượt quét lọc hôm nay.</h2>
            <p className="mt-1 text-sm">
              Nâng cấp gói để xem thêm kết quả quét toàn sàn.
            </p>
            <Link
              href="/plans"
              className="mt-3 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              Xem các gói phân tích
            </Link>
          </section>
        ) : null}

        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>Đang tải...</p> : null}
        {!loading && noRun ? <p>Chưa có phiên quét nào được công bố.</p> : null}

        {!loading && header ? (
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            Phiên dữ liệu: {header.data_session ?? "-"} · Phiên mục tiêu:{" "}
            {header.target_session ?? "-"} · {header.eligible_count}/
            {header.symbol_count} mã đạt điều kiện · Trạng thái: {header.status}{" "}
            · Cập nhật: {formatDateTime(header.latest_attempt)}
          </p>
        ) : null}

        {!loading && header && header.stale_sessions > 0 ? (
          <p className="text-sm text-amber-600 dark:text-amber-400">
            Dữ liệu đang chậm {header.stale_sessions} phiên so với phiên mục
            tiêu {header.expected_session ?? "-"}.
          </p>
        ) : null}

        {!loading && !noRun && header && rows.length === 0 && !quotaExhausted ? (
          <p>Phiên quét này chưa có kết quả.</p>
        ) : null}

        {!loading && rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                  <th className="px-2 py-2 font-medium">Hạng</th>
                  <th className="px-2 py-2 font-medium">Mã</th>
                  <th className="px-2 py-2 font-medium">Điểm tổng</th>
                  <th className="px-2 py-2 font-medium">Đánh giá</th>
                  <th className="px-2 py-2 font-medium">Giá</th>
                  <th className="px-2 py-2 font-medium">Đạt điều kiện cứng</th>
                  <th className="px-2 py-2 font-medium">Lý do loại</th>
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
                    <td className="px-2 py-2">{row.hard_pass ? "Có" : "Không"}</td>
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
              <h2 className="font-semibold">{selected.symbol} · Chi tiết screening</h2>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="text-sm underline"
              >
                Đóng
              </button>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
              <div>
                <dt className="text-zinc-500">Điểm tổng</dt>
                <dd>{selected.overall_score}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Đánh giá</dt>
                <dd>{selected.assessment}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Hạng tổng thể</dt>
                <dd>{selected.rank_overall ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Hạng phân phối</dt>
                <dd>{selected.rank_distribution ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Đạt điều kiện cứng</dt>
                <dd>{selected.hard_pass ? "Có" : "Không"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Giá</dt>
                <dd>{summarizeRecord(selected.price_summary)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Bối cảnh khối lượng</dt>
                <dd>{summarizeRecord(selected.volume_context)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">Lý do loại</dt>
                <dd>{joinReasons(selected.rejection_reasons) || "-"}</dd>
              </div>
            </dl>
            <Link
              href={`/analysis?symbol=${encodeURIComponent(selected.symbol)}`}
              className="mt-4 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              Mở Quant để phân tích chuyên sâu
            </Link>
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}
