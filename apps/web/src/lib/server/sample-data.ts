// Đọc dữ liệu mẫu do apps/web/sample-data/generate.py sinh ra bằng chính engine.

import type {
  AnalysisOptions,
  AnalysisReport,
  CwScreen,
  FuturesBoard,
  Plan,
  ScreeningRun,
  Slot,
  VolSmile,
} from "../api/types";

type DerivativesFile = { futures: FuturesBoard; cw_screen: CwScreen; smile: VolSmile };
type AnalysisFile = { options: AnalysisOptions; reports: Record<string, AnalysisReport> };

export async function loadScreeningRun(slot: Slot): Promise<ScreeningRun> {
  const m =
    slot === "AM"
      ? await import("../../../sample-data/screening-AM.json")
      : await import("../../../sample-data/screening-PM.json");
  return m.default as unknown as ScreeningRun;
}

export async function loadAnalysis(): Promise<AnalysisFile> {
  return (await import("../../../sample-data/analysis.json")).default as unknown as AnalysisFile;
}

export async function loadDerivatives(): Promise<DerivativesFile> {
  return (await import("../../../sample-data/derivatives.json")).default as unknown as DerivativesFile;
}

export async function loadPlans(): Promise<Plan[]> {
  return (await import("../../../sample-data/plans.json")).default.plans as unknown as Plan[];
}
