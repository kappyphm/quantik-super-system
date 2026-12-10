"use client";

import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";
import type { ScreeningRow } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { formatNumber } from "@/components/quant/format";
import { assessment, detailFacts, rejectionText } from "./labels";

function Metric({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="scr-metric">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

/** Scan details for one stock, shown in place under its row or card. */
export function RowDetail({ row, onClose }: { row: ScreeningRow; onClose: () => void }) {
  const t = useT();
  const tag = assessment(row.assessment, t);
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    ref.current?.focus({ preventScroll: true });
  }, [row.symbol]);
  return (
    <section
      tabIndex={-1}
      className="scr-detail motion-pop"
      aria-label={`${row.symbol} · ${t("chi_tiet_screening")}`}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
      ref={ref}
    >
      <div className="scr-heading">
        <h3>
          {row.symbol} · {t("chi_tiet_screening")}
        </h3>
        <button type="button" onClick={onClose} className="scr-button">
          {t("dong")}
        </button>
      </div>
      <dl className="scr-metrics">
        <Metric label={t("diem_quet_100")} value={formatNumber(row.overall_score, 0)} />
        <Metric label={t("danh_gia_2")} value={<span className={`scr-chip scr-chip-${tag.tone}`}>{tag.label}</span>} />
        <Metric label={t("hang_tong_the")} value={row.rank_overall ?? "-"} />
        <Metric label={t("hang_phan_phoi")} value={row.rank_distribution ?? "-"} />
        {detailFacts(row, t).map((fact) => (
          <Metric key={fact.label} label={fact.label} value={fact.text} />
        ))}
        <Metric label={t("dat_dieu_kien_cung")} value={row.hard_pass ? t("co") : t("khong")} />
        <Metric label={t("ly_do_loai")} value={rejectionText(row.rejection_reasons, t) || "-"} />
      </dl>
      <div className="scr-actions">
        <Link href={`/analysis?symbol=${encodeURIComponent(row.symbol)}`} className="scr-primary">
          {t("xem_phan_tich_ma", { symbol: row.symbol })} ↗
        </Link>
      </div>
    </section>
  );
}
