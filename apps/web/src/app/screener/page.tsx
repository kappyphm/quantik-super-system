"use client";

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

export default function ScreenerPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [group, setGroup] = useState("overall");
  const [header, setHeader] = useState<ScreeningRunHeader | null>(null);
  const [rows, setRows] = useState<ScreeningRow[]>([]);
  const [noRun, setNoRun] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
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
        setHeader(data.header);
        setRows(data.rows);
      } catch (err) {
        if (!cancelled && !redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ready, group, router]);

  function onGroupChange(value: string) {
    setGroup(value);
    setLoading(true);
    setError(null);
  }

  if (!ready) {
    return (
      <AppShell title="Quét lọc">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title="Quét lọc">
      <div className="flex flex-col gap-4">
        <div className="flex items-center gap-3">
          <label htmlFor="screener-group" className="text-sm font-medium">
            Nhóm
          </label>
          <select
            id="screener-group"
            value={group}
            onChange={(event) => onGroupChange(event.target.value)}
            className="rounded border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
          >
            {GROUPS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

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

        {!loading && !noRun && header && rows.length === 0 ? (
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
                    className="border-b border-zinc-200 dark:border-zinc-800"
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
      </div>
    </AppShell>
  );
}
