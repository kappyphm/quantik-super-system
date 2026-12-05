import { formatNumber, formatPercent, formatPrice, formatVndCompact } from "@/lib/api/format";
import type { BoardRow, PriceSummary, VolumeContext } from "@/lib/api/types";

export const price = (row: Pick<BoardRow, "price_summary">) => ("close" in row.price_summary ? row.price_summary as PriceSummary : undefined);
export const volume = (row: Pick<BoardRow, "volume_context">) => ("adv20_value_vnd" in row.volume_context ? row.volume_context as VolumeContext : undefined);
export const pctScore = (value: number | null | undefined) => (value == null ? "—" : `${formatNumber(value, 0)}%`);
export const change = (value: number | null | undefined) => formatPercent(value, 2, true);
export { formatNumber, formatPrice, formatVndCompact };
export const assessmentTone: Record<string, "positive" | "info" | "negative" | "neutral" | "warn"> = { STRONG: "positive", LEAN_STRONG: "info", ACCUMULATION: "info", LEAN_ACCUM: "info", DISTRIBUTION: "negative", NEUTRAL: "neutral" };
export const tierTone: Record<string, "positive" | "warn" | "neutral"> = { VERIFIED: "positive", EXPERIMENTAL: "warn", DESCRIPTIVE: "neutral" };
