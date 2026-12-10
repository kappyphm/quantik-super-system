"use client";

import "katex/dist/katex.min.css";
import { useMemo } from "react";
import type { AnalysisReport } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { toDesignReport } from "@/design-quant/adapter";
import { LiveQuantReport } from "@/design-quant/components/quant-live-report";

/** Quant report in the QuanTik---Design reader layout, fed by the analysis service payload. */
export function QuantReport({ report }: { report: AnalysisReport }) {
  const t = useT();
  const view = useMemo(() => (report.deep ? toDesignReport(report) : null), [report]);
  if (!view) return <p className="notice">{t("bao_cao_dinh_dang_cu")}</p>;
  return <LiveQuantReport report={view} />;
}
