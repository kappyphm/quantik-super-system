"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { ScreeningRow } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { TermHint } from "@/components/quant/term-hint";
import { SHEET_COLUMNS, SHEET_COLUMN_COUNT, SHEET_GROUPS, type CellValue } from "./sheet-columns";

function Cell({ value }: { value: CellValue }) {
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
  const tone = value.tone ? `scr-tone-${value.tone}` : "";
  if (value.chip) return <span className={`scr-chip scr-chip-${value.tone ?? "neutral"}`}>{value.text}</span>;
  return <span className={tone}>{value.text}</span>;
}

/** One of the two five-stock sheets: frozen symbol column, grouped headers, a "?" per column. */
export function ScreeningSheet({
  kind,
  title,
  description,
  rows,
  rankOf,
  selected,
  onSelect,
}: {
  kind: "opportunity" | "caution";
  title: string;
  description: string;
  rows: ScreeningRow[];
  rankOf: (row: ScreeningRow) => number | null;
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
      <div className="scr-sheet-heading">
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
                  {rows.map((row) => (
                    <tr
                      key={row.symbol}
                      onClick={() => onSelect(row)}
                      aria-selected={selected === row.symbol}
                    >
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
                            href={`/analysis?symbol=${encodeURIComponent(row.symbol)}`}
                            aria-label={t("phan_tich_quant_ma", { symbol: row.symbol })}
                            title={t("phan_tich_quant_ma", { symbol: row.symbol })}
                            onClick={(event) => event.stopPropagation()}
                          >
                            <ArrowUpRight size={13} aria-hidden="true" />
                          </Link>
                        </span>
                      </th>
                      {SHEET_COLUMNS.map((column) => (
                        <td
                          key={column.key}
                          className={[column.align === "right" ? "scr-num" : "", column.wide ? "scr-wrap" : ""].join(" ").trim() || undefined}
                        >
                          <Cell value={column.value(row, t)} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <ul className="scr-cards scr-mobile-only">
            {rows.map((row) => {
              const values = Object.fromEntries(SHEET_COLUMNS.map((column) => [column.key, column.value(row, t)]));
              return (
                <li key={row.symbol}>
                  <button
                    type="button"
                    className="scr-card"
                    aria-pressed={selected === row.symbol}
                    onClick={() => onSelect(row)}
                  >
                    <span className="scr-card-top">
                      <span className="scr-card-rank">#{rankOf(row) ?? "-"}</span>
                      <b className="scr-card-symbol">{row.symbol}</b>
                      <Cell value={values.assessment} />
                    </span>
                    <Cell value={values.score} />
                    <span className="scr-card-facts">
                      <span>
                        {t("gia")} <b>{values.close.text}</b>
                      </span>
                      <Cell value={values.change1d} />
                      <span>
                        20 {t("phien")} <Cell value={values.change20d} />
                      </span>
                      <span>
                        KL <b>{values.vol_ratio.text}</b>
                      </span>
                    </span>
                    <span className="scr-card-facts">
                      <span>
                        {t("assess_strong")} <b>{values.strong.text}</b>
                      </span>
                      <span>
                        {t("assess_distribution")} <b>{values.distribution.text}</b>
                      </span>
                    </span>
                  </button>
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
        <span>{t("bam_dau_hoi_de_xem_dinh_nghia")}</span>
      </p>
    </section>
  );
}
