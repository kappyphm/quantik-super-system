"use client";

import { LoadingText } from "@/components/loading-text";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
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
  getLatestReportBySymbol,
  getScreeningBoard,
  type ScreeningRow,
  type ScreeningRunHeader,
} from "@/lib/api";
import { useT, type Translate } from "@/lib/i18n";
import { formatDate, formatDateTime } from "@/lib/format";
import { formatNumber } from "@/components/quant/format";
import { assessment, detailFacts, rejectionText, runStatus } from "./labels";
import { ScreeningSheet, type QuantReports } from "./screening-sheet";
import { SHEET_COLUMN_COUNT } from "./sheet-columns";
import "./screener.css";

function topBy(rows: ScreeningRow[], key: "rank_overall" | "rank_distribution"): ScreeningRow[] {
  return rows
    .filter((row) => row[key] != null)
    .sort((a, b) => (a[key] as number) - (b[key] as number))
    .slice(0, 5);
}

function reportSymbols(rows: ScreeningRow[]): string[] {
  return [...new Set([...topBy(rows, "rank_overall"), ...topBy(rows, "rank_distribution")].map((row) => row.symbol))];
}

/** Latest Quant report per symbol, read-only; a failed read counts as no report. */
async function fetchReports(symbols: string[]): Promise<QuantReports> {
  const results = await Promise.allSettled(symbols.map((symbol) => getLatestReportBySymbol(symbol)));
  return Object.fromEntries(
    symbols.map((symbol, index) => {
      const result = results[index];
      return [symbol, result.status === "fulfilled" && result.value ? result.value.report : null];
    }),
  );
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
  const [header, setHeader] = useState<ScreeningRunHeader | null>(null);
  const [rows, setRows] = useState<ScreeningRow[]>([]);
  const [noRun, setNoRun] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [quotaExhausted, setQuotaExhausted] = useState(false);
  const [selected, setSelected] = useState<ScreeningRow | null>(null);
  const [reports, setReports] = useState<QuantReports>({});
  const detailRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!selected) return;
    detailRef.current?.focus({ preventScroll: true });
    detailRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [selected]);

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
        const data = await getScreeningBoard(latest.run.run_id);
        if (cancelled) return;
        setNoRun(false);
        setQuotaExhausted(false);
        setHeader(data.header);
        setRows(data.rows);
        const symbols = reportSymbols(data.rows);
        setReports(Object.fromEntries(symbols.map((symbol) => [symbol, undefined])));
        void fetchReports(symbols).then((loaded) => {
          if (!cancelled) setReports(loaded);
        });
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
  }, [ready, activated, router]);



  const best = topBy(rows, "rank_overall");
  const caution = topBy(rows, "rank_distribution");

  const heading = {
    title: t("quet_toan_san"),
    description: t("mo_ta_quet_5_5", { n: SHEET_COLUMN_COUNT }),
  };

  if (!ready) {
    return (
      <AppShell {...heading}>
        <LoginRequired />
      </AppShell>
    );
  }

  if (!activated) {
    return (
      <AppShell {...heading}>
        <div className="scr-board">
          {checkingLatest ? <LoadingText lines={4} /> : null}
          {!checkingLatest && noRun ? (
            <section className="scr-empty" role="status">
              <h2>{t("chua_co_phien_quet_nao_duoc_cong_bo")}</h2>
            </section>
          ) : null}
          {error ? <ErrorNotice message={error} /> : null}
          {!checkingLatest && !noRun ? (
            <ScanActivation
              t={t}
              onActivate={() => {
                setActivated(true);
                setLoading(true);
              }}
            />
          ) : null}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell {...heading}>
      <div className="scr-board motion-stagger">

        {quotaExhausted ? (
          <section className="scr-empty" role="status">
            <h2>{t("ban_da_dung_het_luot_quet_loc_hom_nay")}</h2>
            <p>{t("nang_cap_goi_de_xem_them_ket_qua_quet_toan_san")}</p>
            <Link href="/plans">{t("xem_cac_goi_phan_tich")}</Link>
          </section>
        ) : null}

        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <LoadingText lines={6} /> : null}
        {!loading && noRun ? (
          <section className="scr-empty" role="status">
            <h2>{t("chua_co_phien_quet_nao_duoc_cong_bo")}</h2>
          </section>
        ) : null}

        {!loading && header ? (
          <div className="scr-heading">
            <p>
              {t("phien_du_lieu_2")}: {formatDate(header.data_session)} · {t("phien_muc_tieu")}:{" "}
              {formatDate(header.target_session)} · {header.eligible_count}/{header.symbol_count}{" "}
              {t("ma_dat_dieu_kien")} · {runStatus(header.status, t)} · {t("cap_nhat")}:{" "}
              {formatDateTime(header.latest_attempt)}
            </p>
          </div>
        ) : null}

        {!loading && header && header.stale_sessions > 0 ? (
          <p className="scr-notice" role="status">
            {t("stale_du_lieu_dang_cham_sessions_phien_so_voi_phie", {
              sessions: header.stale_sessions,
              expected: formatDate(header.expected_session),
            })}
          </p>
        ) : null}

        {!loading && !noRun && header && rows.length === 0 && !quotaExhausted ? (
          <p className="scr-hint">{t("phien_quet_nay_chua_co_ket_qua")}</p>
        ) : null}

        {!loading && rows.length > 0 ? (
          <>
            <ScreeningSheet
              kind="opportunity"
              title={t("sheet_title_best")}
              description={t("sheet_desc_best")}
              rows={best}
              rankOf={(row) => row.rank_overall}
              reports={reports}
              session={header?.data_session ?? null}
              selected={selected?.symbol ?? null}
              onSelect={setSelected}
            />
            <ScreeningSheet
              kind="caution"
              title={t("sheet_title_caution")}
              description={t("sheet_desc_caution")}
              rows={caution}
              rankOf={(row) => row.rank_distribution}
              reports={reports}
              session={header?.data_session ?? null}
              selected={selected?.symbol ?? null}
              onSelect={setSelected}
            />
            <p className="scr-notice">{t("sheet_disclaimer")}</p>
          </>
        ) : null}

        {selected ? (
          <section
            ref={detailRef}
            tabIndex={-1}
            className="scr-detail motion-pop"
            aria-label={`${selected.symbol} · ${t("chi_tiet_screening")}`}
          >
            <div className="scr-heading">
              <h3>
                {selected.symbol} · {t("chi_tiet_screening")}
              </h3>
              <button type="button" onClick={() => setSelected(null)} className="scr-button">
                {t("dong")}
              </button>
            </div>
            <dl className="scr-metrics">
              <Metric label={t("diem_tong_2")} value={formatNumber(selected.overall_score, 0)} />
              <Metric
                label={t("danh_gia_2")}
                value={(() => {
                  const tag = assessment(selected.assessment, t);
                  return <span className={`scr-chip scr-chip-${tag.tone}`}>{tag.label}</span>;
                })()}
              />
              <Metric label={t("hang_tong_the")} value={selected.rank_overall ?? "-"} />
              <Metric label={t("hang_phan_phoi")} value={selected.rank_distribution ?? "-"} />
              {detailFacts(selected, t).map((fact) => (
                <Metric key={fact.label} label={fact.label} value={fact.text} />
              ))}
              <Metric
                label={t("dat_dieu_kien_cung")}
                value={selected.hard_pass ? t("co") : t("khong")}
              />
              <Metric label={t("ly_do_loai")} value={rejectionText(selected.rejection_reasons, t) || "-"} />
            </dl>
            <div className="scr-actions">
              <Link
                href={`/analysis?symbol=${encodeURIComponent(selected.symbol)}`}
                className="scr-primary"
              >
                {t("mo_quant_de_phan_tich_chuyen_sau")} ↗
              </Link>
            </div>
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}

function Metric({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="scr-metric">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

const BAR_COLUMNS = [70, 118, 166, 214, 262, 310, 358, 406];

function ScanActivation({ t, onActivate }: { t: Translate; onActivate: () => void }) {
  return (
    <section className="scr-gate motion-pop" aria-label={t("kich_hoat_ket_qua")}>
      <div className="scr-gate-copy">
        <span className="scr-tag">
          <i /> {t("phan_tich_toan_thi_truong")}
        </span>
        <h2>
          {t("khai_mo_goc_nhin")}
          <br />
          <em>{t("toan_san_2")}</em>
        </h2>
        <p>{t("kham_pha_cac_ma_noi_bat_cac_ma_can_than_trong_va")}</p>
        <button type="button" className="scr-activate" onClick={onActivate}>
          {t("kich_hoat_ket_qua")} <span aria-hidden="true">↗</span>
        </button>
      </div>
      <div className="scr-gate-art">
        <svg className="scr-artwork" viewBox="0 0 540 320" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="scan-beam" x1="0" y1="320" x2="540" y2="0" gradientUnits="userSpaceOnUse">
              <stop stopColor="#ff792b" stopOpacity="0" />
              <stop offset=".5" stopColor="#ff792b" />
              <stop offset="1" stopColor="#ff792b" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d="M40 230 290 88 500 210 250 352Z" fill="#0f3528" fillOpacity=".42" stroke="#2d7758" />
          <path d="M40 190 290 48 500 170 250 312Z" stroke="#2d7758" strokeOpacity=".45" />
          <path d="M10 253 294 87 539 227" stroke="url(#scan-beam)" strokeWidth="3" />
          {BAR_COLUMNS.map((x, i) => {
            const color = i === 3 || i === 6 ? "#ff792b" : "#55dfaa";
            return (
              <g key={x} transform={`translate(${x} ${190 - i * 13})`} stroke={color}>
                <path d="M0-30V38" />
                <rect
                  x="-6"
                  y={i % 2 ? -9 : -17}
                  width="12"
                  height={i % 2 ? 30 : 23}
                  fill={color}
                />
              </g>
            );
          })}
          <circle cx="292" cy="122" r="55" stroke="#7be8b7" strokeOpacity=".6" />
          <path d="m330 163 45 44" stroke="#ff792b" strokeWidth="8" />
          <path d="M292 43V60M292 184V201M213 122H230M354 122H371" stroke="#7be8b7" />
        </svg>
        <span>
          {t("du_lieu_cong_bo")}
          <br />
          {t("khong_phai")} <b>{t("loi_khuyen")}</b>
        </span>
      </div>
      <div className="scr-gate-features">
        <div>
          <b>01 / {t("toan_thi_truong")}</b>
          <span>{t("tong_hop_theo_san_va_doanh_nghiep")}</span>
        </div>
        <div>
          <b>02 / {t("co_hoi_rui_ro")}</b>
          <span>{t("so_sanh_cac_ma_noi_bat_va_can_than_trong")}</span>
        </div>
        <div>
          <b>03 / {t("tung_co_phieu")}</b>
          <span>{t("mo_chi_tiet_danh_gia_cho_ma_ban_chon")}</span>
        </div>
      </div>
    </section>
  );
}
