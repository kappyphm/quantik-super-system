"use client";

import { Download } from "lucide-react";
import { useMemo, useState } from "react";
import { Panel } from "@/components/app-shell";
import type { AnalysisReport } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { buildFullReport } from "./model";
import { FullReportView } from "./report-view";

export const FULL_REPORT_ID = "bao-cao-tong-quat";

/** Overall report built from the analysis on screen, with a PDF copy of the same content. */
export function FullReportPanel({ report, createdAt }: { report: AnalysisReport; createdAt?: string | null }) {
  const t = useT();
  const full = useMemo(() => buildFullReport(report, createdAt), [report, createdAt]);
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "busy" | "error">("idle");
  if (!full) return null;
  const current = full;

  async function download() {
    setState("busy");
    try {
      const { renderReportPdf } = await import("./pdf");
      const url = URL.createObjectURL(await renderReportPdf(current));
      const link = document.createElement("a");
      link.href = url;
      link.download = current.fileName;
      document.body.append(link);
      link.click();
      link.remove();
      // Safari reads the blob after the click returns.
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
      setState("idle");
    } catch (err) {
      console.error(err);
      setState("error");
    }
  }

  return (
    <div id={FULL_REPORT_ID} className="scroll-mt-4">
      <Panel
        title={t("bao_cao_tong_quat")}
        action={
          <button type="button" className="btn-primary min-h-11 shrink-0" disabled={state === "busy"} aria-busy={state === "busy"} onClick={() => void download()}>
            <Download size={18} aria-hidden="true" />
            {state === "busy" ? t("dang_tao_pdf") : t("tai_pdf")}
          </button>
        }
      >
        <div className="grid gap-7 px-[22px] py-5 max-[640px]:px-4">
          {state === "error" ? <p role="alert" className="notice negative">{t("khong_tao_duoc_pdf")}</p> : null}
          <div>
            <p className="text-4xl font-semibold tracking-[-1px]">{full.symbol}</p>
            <p className="mt-2 text-2xl leading-[1.35] font-semibold tracking-[-0.4px] max-[640px]:text-xl">{full.headline}</p>
            <p className="mt-2 text-sm text-[var(--muted)]">{t("bao_cao_tong_quat_phien", { session: full.session, time: full.createdAt })}</p>
          </div>
          <FullReportView report={full} sections={open ? full.sections : full.sections.slice(0, 1)} />
          <button type="button" className="btn-secondary min-h-11 w-full" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
            {open ? t("thu_gon_bao_cao") : t("xem_toan_bo_bao_cao", { count: full.sections.length })}
          </button>
          <p className="text-[13px] leading-[1.7] text-[var(--muted)]">{full.disclaimer}</p>
        </div>
      </Panel>
    </div>
  );
}
