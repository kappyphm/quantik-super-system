"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { AnalysisReport, ScreeningRow } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useT, type Translate } from "@/lib/i18n";
import { TermHint } from "@/components/quant/term-hint";
import { assessment } from "./labels";
import { SHEET_COLUMNS, SHEET_COLUMN_COUNT, SHEET_GROUPS, type CellValue } from "./sheet-columns";

export type QuantReports = Record<string, AnalysisReport | null | undefined>;

function Cell({ value, t }: { value: CellValue; t: Translate }) {
  if (value == null) {
    return (
      <span className="scr-missing" aria-label={t("chua_co_du_lieu")}>
        —
      </span>
    );
  }
  if (value.bar != null) {
    const clamped = Math.max(0, Math.min(100, value.bar));
    return (
      <span className="scr-score">
        <span className="scr-score-track" aria-hidden="true">
          <span style={{ width: `${clamped}%` }} />
        </span>
        <span className="scr-score-value">{value.text}</span>
      </span>
    );
  }
  if (value.chip) return <span className={`scr-chip scr-chip-${value.tone ?? "neutral"}`}>{value.text}</span>;
  return <span className={value.tone ? `scr-tone-${value.tone}` : undefined}>{value.text}</span>;
}

function analyseHref(symbol: string) {
  return `/analysis?symbol=${encodeURIComponent(symbol)}`;
}

/**
 * One of the two five-stock sheets. Screening supplies the stocks and their order;
 * Quant columns come from the user's latest report for each symbol, when one exists.
 */
export function ScreeningSheet({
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
  onSelect: (row: ScreeningRow) => void;
}) {
  const t = useT();
  const spans = SHEET_GROUPS.map((group) => ({
    ...group,
    span: SHEET_COLUMNS.filter((column) => column.group === group.id).length + (group.id === "overview" ? 1 : 0),
  }));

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
            <div className="scr-scroll" tabIndex={0} role="region" aria-label={`${title} · ${t("cuon_ngang_de_xem")}`}>
              <table className="scr-table scr-sheet-table">
                <caption className="sr-only">
                  {title}: {SHEET_COLUMN_COUNT} {t("cot")}
                </caption>
                <thead>
                  <tr className="scr-group-row">
                    {spans.map((group) => (
                      <th key={group.id} colSpan={group.span} scope="colgroup">
                        {t(group.label)}
                      </th>
                    ))}
                  </tr>
                  <tr>
                    <th scope="col">{t("ma_2")}</th>
                    {SHEET_COLUMNS.map((column) => (
                      <th key={column.key} scope="col" className={column.align === "right" ? "scr-num" : undefined}>
                        <span className="inline-flex items-center gap-1">
                          {t(column.label)}
                          <TermHint label={t(column.label)} placement="bottom">
                            {t(column.hint)}
                          </TermHint>
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => {
                    const report = reports[row.symbol] ?? null;
                    const loadingReport = reports[row.symbol] === undefined;
                    const tag = assessment(row.assessment, t);
                    const reportSession = report?.last_session ?? null;
                    return (
                      <tr key={row.symbol} onClick={() => onSelect(row)} aria-selected={selected === row.symbol}>
                        <th scope="row">
                          <span className="scr-symbol-line">
                            <small>{String(rankOf(row) ?? "-").padStart(2, "0")}</small>
                            <button
                              type="button"
                              className="scr-symbol"
                              onClick={(event) => {
                                event.stopPropagation();
                                onSelect(row);
                              }}
                            >
                              {row.symbol}
                            </button>
                            <Link
                              className="scr-quant-link"
                              href={analyseHref(row.symbol)}
                              aria-label={t("phan_tich_quant_ma", { symbol: row.symbol })}
                              title={t("phan_tich_quant_ma", { symbol: row.symbol })}
                              onClick={(event) => event.stopPropagation()}
                            >
                              <ArrowUpRight size={13} aria-hidden="true" />
                            </Link>
                          </span>
                          <span className={`scr-chip scr-chip-${tag.tone} scr-chip-small`}>{tag.label}</span>
                        </th>
                        {SHEET_COLUMNS.map((column) => {
                          const className =
                            [column.align === "right" ? "scr-num" : "", column.wide ? "scr-wrap" : ""].join(" ").trim() ||
                            undefined;
                          if (column.key === "action" && !report) {
                            return (
                              <td key={column.key} className={className}>
                                {loadingReport ? (
                                  <span className="skeleton block h-3 w-20" aria-hidden="true" />
                                ) : (
                                  <Link
                                    href={analyseHref(row.symbol)}
                                    className="scr-analyse-link"
                                    onClick={(event) => event.stopPropagation()}
                                  >
                                    {t("phan_tich_ma_nay")}
                                  </Link>
                                )}
                              </td>
                            );
                          }
                          return (
                            <td key={column.key} className={className}>
                              <Cell value={column.value({ row, report, t })} t={t} />
                              {column.key === "action" && reportSession && session && reportSession !== session ? (
                                <small className="scr-report-session">
                                  {t("bao_cao_phien", { date: formatDate(reportSession) })}
                                </small>
                              ) : null}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <ul className="scr-cards scr-mobile-only">
            {rows.map((row) => {
              const report = reports[row.symbol] ?? null;
              const tag = assessment(row.assessment, t);
              const value = (key: string) =>
                SHEET_COLUMNS.find((column) => column.key === key)?.value({ row, report, t }) ?? null;
              return (
                <li key={row.symbol}>
                  <div className="scr-card" data-selected={selected === row.symbol || undefined}>
                    <button type="button" className="scr-card-top" onClick={() => onSelect(row)}>
                      <span className="scr-card-rank">#{rankOf(row) ?? "-"}</span>
                      <b className="scr-card-symbol">{row.symbol}</b>
                      <span className={`scr-chip scr-chip-${tag.tone}`}>{tag.label}</span>
                    </button>
                    {report ? (
                      <>
                        <span className="scr-card-facts">
                          <Cell value={value("action")} t={t} />
                          <Cell value={value("score")} t={t} />
                        </span>
                        <span className="scr-card-facts">
                          <span>
                            {t("sheet_col_net_forecast")} <Cell value={value("net_forecast")} t={t} />
                          </span>
                          <span>
                            {t("lbl_sharpe")} <Cell value={value("sharpe")} t={t} />
                          </span>
                        </span>
                        {report.deep?.trade_plan?.valid ? (
                          <span className="scr-card-facts">
                            <span>
                              {t("sheet_col_entry")} <b>{value("entry")?.text}</b>
                            </span>
                            <span>
                              {t("sheet_col_stop_loss")} <b>{value("stop_loss")?.text}</b>
                            </span>
                            <span>
                              {t("sheet_col_tp1")} <b>{value("take_profit_1")?.text}</b>
                            </span>
                          </span>
                        ) : null}
                      </>
                    ) : reports[row.symbol] === null ? (
                      <Link href={analyseHref(row.symbol)} className="scr-analyse-link">
                        {t("phan_tich_ma_nay")} ↗
                      </Link>
                    ) : (
                      <span className="skeleton block h-3 w-32" aria-hidden="true" />
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}

      <p className="scr-sheet-footer">
        <span>
          {SHEET_COLUMN_COUNT} {t("cot")} · {t("cuon_ngang_de_xem")} ↔
        </span>
        <span>{t("sheet_footer_quant")}</span>
      </p>
    </section>
  );
}
