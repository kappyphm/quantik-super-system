"use client";

import Link from "next/link";
import { Fragment, useRef } from "react";
import type { ScreeningRow } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useT, type Translate } from "@/lib/i18n";
import { formatNumber } from "@/components/quant/format";
import { floorScore } from "@/design-quant/lib/quant-first-screen";
import { TermHint } from "@/components/quant/term-hint";
import { CRITERIA, sheetEvidence, type Evidence } from "./evidence";
import { assessment } from "./labels";
import { RowDetail } from "./row-detail";
import type { QuantReports } from "./screening-sheet";

const ACTIONS: Record<string, { key: "action_plan" | "action_watch" | "action_avoid"; tone: string }> = {
  BUY_NOW: { key: "action_plan", tone: "positive" },
  WATCH: { key: "action_watch", tone: "neutral" },
  AVOID: { key: "action_avoid", tone: "negative" },
};

function Reasons({ ev, t, empty, tone }: { ev: Evidence; t: Translate; empty: string; tone: string }) {
  if (!ev.known) return <span className="scr-missing">{t("thieu_du_lieu_tieu_chi")}</span>;
  if (ev.passed.length === 0) {
    return (
      <span className="scr-reason-empty">
        {empty}
        {ev.unavailable > 0 ? ` · ${t("n_tieu_chi_thieu_du_lieu", { n: ev.unavailable })}` : ""}
      </span>
    );
  }
  const shown = ev.passed.slice(0, 3);
  return (
    <span className="scr-reasons">
      {shown.map((code) => (
        <span key={code} className={`scr-reason scr-reason-${tone}`}>
          {t(CRITERIA[code])}
        </span>
      ))}
      {ev.passed.length > shown.length ? <span className="scr-reason-more">+{ev.passed.length - shown.length}</span> : null}
    </span>
  );
}

function QuantCell({ symbol, reports, session, t }: { symbol: string; reports: QuantReports; session: string | null; t: Translate }) {
  const report = reports[symbol];
  if (report === undefined) return <span className="skeleton block h-3 w-20" aria-hidden="true" />;
  if (!report) return <span className="scr-missing">{t("chua_co_bao_cao_quant")}</span>;
  const score = report.deep?.final_score?.score;
  const action = ACTIONS[report.deep?.action?.action ?? ""];
  const reportSession = report.last_session ?? null;
  return (
    <span className="scr-quant">
      {action ? <span className={`scr-chip scr-chip-${action.tone} scr-chip-small`}>{t(action.key)}</span> : null}
      <span className="font-mono">
        {typeof score === "number" ? formatNumber(floorScore(score), 1) : "—"}
        <small>/100</small>
      </span>
      {reportSession && reportSession !== session ? (
        <small className="scr-report-session">{t("bao_cao_phien", { date: formatDate(reportSession) })}</small>
      ) : null}
    </span>
  );
}

/** The default sheet view: who, why, what to check, and the way into the report. */
export function CompactSheet({
  kind,
  title,
  description,
  rows,
  rankOf,
  reports,
  session,
  selected,
  onSelect,
}: {
  kind: "opportunity" | "caution";
  title: string;
  description: string;
  rows: ScreeningRow[];
  rankOf: (row: ScreeningRow) => number | null;
  reports: QuantReports;
  session: string | null;
  selected: string | null;
  onSelect: (row: ScreeningRow | null) => void;
}) {
  const t = useT();
  const openers = useRef<Record<string, HTMLButtonElement | null>>({});
  const rankLabel = kind === "opportunity" ? t("hang_quet") : t("hang_phan_phoi");
  const emptyWhy = t("chua_co_tieu_chi_dat");
  const emptyCheck = kind === "opportunity" ? t("khong_co_dau_hieu_phan_phoi") : t("khong_co_tin_hieu_nguoc");

  function close(symbol: string) {
    onSelect(null);
    requestAnimationFrame(() => openers.current[symbol]?.focus());
  }

  function toggle(row: ScreeningRow) {
    if (selected === row.symbol) close(row.symbol);
    else onSelect(row);
  }

  return (
    <section className={`scr-sheet scr-sheet-${kind}`} aria-label={title}>
      <div className="scr-sheet-heading aurora-card aurora-strip">
        <div>
          <span className="scr-sheet-eyebrow">
            {kind === "opportunity" ? t("sheet_eyebrow_opportunity") : t("sheet_eyebrow_caution")}
          </span>
          <h3>{title}</h3>
          <p>{description}</p>
        </div>
        <span className="scr-row-count">
          <b>{String(rows.length).padStart(2, "0")}</b> / 05 {t("ma_3")}
        </span>
      </div>

      {rows.length === 0 ? (
        <p role="status" className="scr-hint">
          {t("chua_co_ma_phu_hop")}
        </p>
      ) : (
        <>
          <div className="scr-table-frame scr-desktop-only">
            <table className="scr-table scr-compact-table">
              <thead>
                <tr>
                  <th scope="col">{t("ma_2")}</th>
                  <th scope="col">
                    <span className="inline-flex items-center gap-1">
                      {t("hang_phien")}
                      <TermHint label={t("hang_phien")} placement="bottom">
                        {t("hang_phien_hint")}
                      </TermHint>
                    </span>
                  </th>
                  <th scope="col">{t("vi_sao_xuat_hien")}</th>
                  <th scope="col">{t("dieu_can_kiem_tra")}</th>
                  <th scope="col">
                    <span className="inline-flex items-center gap-1">
                      {t("ket_luan_quant")}
                      <TermHint label={t("ket_luan_quant")} placement="bottom">
                        {t("ket_luan_quant_hint")}
                      </TermHint>
                    </span>
                  </th>
                  <th scope="col">
                    <span className="sr-only">{t("xem_phan_tich")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const tag = assessment(row.assessment, t);
                  const ev = sheetEvidence(row, kind);
                  const open = selected === row.symbol;
                  return (
                    <Fragment key={row.symbol}>
                      <tr aria-selected={open}>
                        <th scope="row">
                          <button
                            type="button"
                            className="scr-symbol"
                            aria-expanded={open}
                            ref={(el) => {
                              openers.current[row.symbol] = el;
                            }}
                            onClick={() => toggle(row)}
                          >
                            {row.symbol}
                          </button>
                        </th>
                        <td>
                          <span className="scr-rank">
                            <small>
                              {rankLabel} #{rankOf(row) ?? "-"}
                            </small>
                            <span className={`scr-chip scr-chip-${tag.tone} scr-chip-small`}>{tag.label}</span>
                          </span>
                        </td>
                        <td className="scr-wrap">
                          <Reasons ev={ev.why} t={t} empty={emptyWhy} tone={kind === "opportunity" ? "positive" : "negative"} />
                        </td>
                        <td className="scr-wrap">
                          <Reasons ev={ev.check} t={t} empty={emptyCheck} tone={kind === "opportunity" ? "negative" : "positive"} />
                        </td>
                        <td>
                          <QuantCell symbol={row.symbol} reports={reports} session={session} t={t} />
                        </td>
                        <td>
                          <Link href={`/analysis?symbol=${encodeURIComponent(row.symbol)}`} className="scr-analyse-link">
                            {t("xem_phan_tich")} ↗
                          </Link>
                        </td>
                      </tr>
                      {open ? (
                        <tr className="scr-detail-row">
                          <td colSpan={6}>
                            <RowDetail row={row} onClose={() => close(row.symbol)} />
                          </td>
                        </tr>
                      ) : null}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>

          <ul className="scr-cards scr-mobile-only">
            {rows.map((row) => {
              const tag = assessment(row.assessment, t);
              const ev = sheetEvidence(row, kind);
              const open = selected === row.symbol;
              return (
                <li key={row.symbol}>
                  <div className="scr-card" data-selected={open || undefined}>
                    <div className="scr-card-top">
                      <span className="scr-card-rank">
                        {rankLabel} #{rankOf(row) ?? "-"}
                      </span>
                      <b className="scr-card-symbol">{row.symbol}</b>
                      <span className={`scr-chip scr-chip-${tag.tone}`}>{tag.label}</span>
                    </div>
                    {session ? (
                      <small className="scr-card-session">{t("phien_quet_ngay", { date: formatDate(session) })}</small>
                    ) : null}
                    <div className="scr-card-block">
                      <small>{t("vi_sao_xuat_hien")}</small>
                      <Reasons ev={ev.why} t={t} empty={emptyWhy} tone={kind === "opportunity" ? "positive" : "negative"} />
                    </div>
                    <div className="scr-card-block">
                      <small>{t("dieu_can_kiem_tra")}</small>
                      <Reasons ev={ev.check} t={t} empty={emptyCheck} tone={kind === "opportunity" ? "negative" : "positive"} />
                    </div>
                    <div className="scr-card-block">
                      <small>{t("ket_luan_quant")}</small>
                      <QuantCell symbol={row.symbol} reports={reports} session={session} t={t} />
                    </div>
                    <div className="scr-card-actions">
                      <button
                        type="button"
                        className="scr-button"
                        aria-expanded={open}
                        ref={(el) => {
                          openers.current[`m-${row.symbol}`] = el;
                        }}
                        onClick={() => {
                          if (open) {
                            onSelect(null);
                            requestAnimationFrame(() => openers.current[`m-${row.symbol}`]?.focus());
                          } else onSelect(row);
                        }}
                      >
                        {open ? t("dong") : t("chi_tiet")}
                      </button>
                      <Link href={`/analysis?symbol=${encodeURIComponent(row.symbol)}`} className="scr-primary">
                        {t("xem_phan_tich")} ↗
                      </Link>
                    </div>
                  </div>
                  {open ? (
                    <RowDetail
                      row={row}
                      onClose={() => {
                        onSelect(null);
                        requestAnimationFrame(() => openers.current[`m-${row.symbol}`]?.focus());
                      }}
                    />
                  ) : null}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
