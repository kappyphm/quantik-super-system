import type { ScreeningRow } from "@/lib/api";
import type { DictionaryKey } from "@/lib/i18n";

/** Labels for the 21 scan criteria (S strong, A accumulation, D distribution). */
export const CRITERIA: Record<string, DictionaryKey> = {
  S1: "crit_s1",
  S2: "crit_s2",
  S3: "crit_s3",
  S4: "crit_s4",
  S5: "crit_s5",
  S6: "crit_s6",
  S7: "crit_s7",
  A1: "crit_a1",
  A2: "crit_a2",
  A3: "crit_a3",
  A4: "crit_a4",
  A5: "crit_a5",
  A6: "crit_a6",
  A7: "crit_a7",
  D1: "crit_d1",
  D2: "crit_d2",
  D3: "crit_d3",
  D4: "crit_d4",
  D5: "crit_d5",
  D6: "crit_d6",
  D7: "crit_d7",
};

type Group = "strong" | "accumulation" | "distribution";

export type Evidence = { passed: string[]; unavailable: number; known: boolean };

function criteria(row: ScreeningRow, group: Group): Record<string, { state?: string }> | null {
  const g = row.groups?.[group] as { criteria?: Record<string, { state?: string }> } | undefined;
  return g?.criteria && typeof g.criteria === "object" ? g.criteria : null;
}

/** Criteria that actually passed in the given groups, from the scan payload only. */
export function evidence(row: ScreeningRow, groups: Group[]): Evidence {
  const passed: string[] = [];
  let unavailable = 0;
  let known = false;
  for (const group of groups) {
    const items = criteria(row, group);
    if (!items) continue;
    known = true;
    for (const [code, item] of Object.entries(items)) {
      if (item?.state === "TRUE" && CRITERIA[code]) passed.push(code);
      else if (item?.state === "UNAVAILABLE") unavailable += 1;
    }
  }
  return { passed, unavailable, known };
}

/** Why the stock is on a sheet, and what to check before acting on it. */
export function sheetEvidence(row: ScreeningRow, kind: "opportunity" | "caution") {
  return kind === "opportunity"
    ? { why: evidence(row, ["strong", "accumulation"]), check: evidence(row, ["distribution"]) }
    : { why: evidence(row, ["distribution"]), check: evidence(row, ["strong", "accumulation"]) };
}
