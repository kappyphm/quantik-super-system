"use client";

import "katex/dist/katex.min.css";
import { useMemo } from "react";
import type { AnalysisReport } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { toDesignReport } from "@/design-quant/adapter";
import { QuantFirstScreen } from "@/design-quant/components/quant-first-screen";
import { LiveQuantReport } from "@/design-quant/components/quant-live-report";

/** Quant report in the QuanTik---Design reader layout, fed by the analysis service payload. */
export function QuantReport({ report }: { report: AnalysisReport }) {
  const t = useT();
  const view = useMemo(() => (report.deep ? toDesignReport(report) : null), [report]);
  if (!view) return <p className="notice">{t("bao_cao_dinh_dang_cu")}</p>;
  return (
    <div className="grid min-w-0 gap-4">
      <QuantFirstScreen report={report} />
      <p className="notice text-[13px] leading-[1.6]">{t("canh_bao_mo_hinh")}</p>
      <LiveQuantReport report={view} />
    </div>
  );
}
