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
    { value: "overall", label: t("tong_the") },
    { value: "distribution", label: t("phan_phoi") },
    { value: "strong", label: t("manh") },
    { value: "accumulation", label: t("tich_luy") },
    { value: "all", label: t("tat_ca") },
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
      <AppShell title={t("quet_toan_san")}>
        <LoginRequired />
      </AppShell>
    );
  }

  if (!activated) {
    return (
      <AppShell title={t("quet_toan_san")}>
        <div className="flex flex-col gap-6">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {t("hai_bang_xep_hang_theo_ban_quet_gan_nhat_da_cong")}
          </p>
          {checkingLatest ? <p>{t("dang_tai")}</p> : null}
          {!checkingLatest && noRun ? (
            <p>{t("chua_co_phien_quet_nao_duoc_cong_bo")}</p>
          ) : null}
          {error ? <ErrorNotice message={error} /> : null}
          {!checkingLatest && !noRun ? (
          <section className="rounded-lg border border-zinc-200 p-6 dark:border-zinc-800">
            <p className="text-xs font-semibold tracking-wide text-orange-600">
              {t("phan_tich_toan_thi_truong")}
            </p>
            <h2 className="mt-2 text-2xl font-semibold">
              {t("khai_mo_goc_nhin_toan_san")}
            </h2>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              {t("kham_pha_cac_ma_noi_bat_cac_ma_can_than_trong_va")}
            </p>
            <button
              type="button"
              onClick={() => {
                setActivated(true);
                setLoading(true);
              }}
              className="mt-4 rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("kich_hoat_ket_qua")}
            </button>
          </section>
          ) : null}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title={t("quet_toan_san")}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          {t("hai_bang_xep_hang_theo_ban_quet_gan_nhat_da_cong")}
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
            <h2 className="font-semibold">{t("ban_da_dung_het_luot_quet_loc_hom_nay")}</h2>
            <p className="mt-1 text-sm">
              {t("nang_cap_goi_de_xem_them_ket_qua_quet_toan_san")}
            </p>
            <Link
              href="/plans"
              className="mt-3 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("xem_cac_goi_phan_tich")}
            </Link>
          </section>
        ) : null}

        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>{t("dang_tai")}</p> : null}
        {!loading && noRun ? <p>{t("chua_co_phien_quet_nao_duoc_cong_bo")}</p> : null}

        {!loading && header ? (
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {t("phien_du_lieu_2")}: {header.data_session ?? "-"} ·{" "}
            {t("phien_muc_tieu")}: {header.target_session ?? "-"} ·{" "}
            {header.eligible_count}/{header.symbol_count} {t("ma_dat_dieu_kien")} ·{" "}
            {t("trang_thai")}: {header.status} · {t("cap_nhat")}:{" "}
            {formatDateTime(header.latest_attempt)}
          </p>
        ) : null}

        {!loading && header && header.stale_sessions > 0 ? (
          <p className="text-sm text-amber-600 dark:text-amber-400">
            {t("stale_du_lieu_dang_cham_sessions_phien_so_voi_phie", {
              sessions: header.stale_sessions,
              expected: header.expected_session ?? "-",
            })}
          </p>
        ) : null}

        {!loading && !noRun && header && rows.length === 0 && !quotaExhausted ? (
          <p>{t("phien_quet_nay_chua_co_ket_qua")}</p>
        ) : null}

        {!loading && rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                  <th className="px-2 py-2 font-medium">{t("hang")}</th>
                  <th className="px-2 py-2 font-medium">{t("ma_2")}</th>
                  <th className="px-2 py-2 font-medium">{t("diem_tong_2")}</th>
                  <th className="px-2 py-2 font-medium">{t("danh_gia_2")}</th>
                  <th className="px-2 py-2 font-medium">{t("gia")}</th>
                  <th className="px-2 py-2 font-medium">{t("dat_dieu_kien_cung")}</th>
                  <th className="px-2 py-2 font-medium">{t("ly_do_loai")}</th>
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
                    <td className="px-2 py-2">{row.hard_pass ? t("co") : t("khong")}</td>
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
              <h2 className="font-semibold">{selected.symbol} · {t("chi_tiet_screening")}</h2>
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="text-sm underline"
              >
                {t("dong")}
              </button>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
              <div>
                <dt className="text-zinc-500">{t("diem_tong_2")}</dt>
                <dd>{selected.overall_score}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("danh_gia_2")}</dt>
                <dd>{selected.assessment}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("hang_tong_the")}</dt>
                <dd>{selected.rank_overall ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("hang_phan_phoi")}</dt>
                <dd>{selected.rank_distribution ?? "-"}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("dat_dieu_kien_cung")}</dt>
                <dd>{selected.hard_pass ? t("co") : t("khong")}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("gia")}</dt>
                <dd>{summarizeRecord(selected.price_summary)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("boi_canh_khoi_luong")}</dt>
                <dd>{summarizeRecord(selected.volume_context)}</dd>
              </div>
              <div>
                <dt className="text-zinc-500">{t("ly_do_loai")}</dt>
                <dd>{joinReasons(selected.rejection_reasons) || "-"}</dd>
              </div>
            </dl>
            <Link
              href={`/analysis?symbol=${encodeURIComponent(selected.symbol)}`}
              className="mt-4 inline-block rounded bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600"
            >
              {t("mo_quant_de_phan_tich_chuyen_sau")}
            </Link>
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}
