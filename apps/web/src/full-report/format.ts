/** Vietnamese number formats for the full report. Missing values render as a dash. */
export const DASH = "–";

export const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function num(v: unknown, digits = 2): string {
  if (!isNum(v)) return DASH;
  const rounded = Number(v.toFixed(digits));
  return (Object.is(rounded, -0) ? 0 : rounded)
    .toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits })
    .replace("-", "−");
}

/** Ratio → percent, e.g. 0.0123 → "1,2%". */
export const pct = (v: unknown, digits = 1): string => (isNum(v) ? `${num(v * 100, digits)}%` : DASH);

/** Ratio → percent with an explicit sign, e.g. 0.0123 → "+1,2%". */
export const signedPct = (v: unknown, digits = 1): string =>
  isNum(v) ? `${Number((v * 100).toFixed(digits)) > 0 ? "+" : ""}${pct(v, digits)}` : DASH;

export const vnd = (v: unknown): string => (isNum(v) ? num(Math.round(v), 0) : DASH);

/** Large VND amounts, e.g. 494109165541 → "494,1 tỷ". */
export function vndShort(v: unknown): string {
  if (!isNum(v)) return DASH;
  if (Math.abs(v) >= 1e9) return `${num(v / 1e9, 1)} tỷ`;
  if (Math.abs(v) >= 1e6) return `${num(v / 1e6, 1)} triệu`;
  return vnd(v);
}

/** "2026-12-22" → "22/12/2026". */
export function day(v: unknown): string {
  const m = typeof v === "string" ? /^(\d{4})-(\d{2})-(\d{2})/.exec(v) : null;
  return m ? `${m[3]}/${m[2]}/${m[1]}` : DASH;
}

export const dayShort = (v: unknown): string => day(v).slice(0, 5);

export function dateTime(v: unknown): string {
  const d = typeof v === "string" ? new Date(v) : null;
  if (!d || Number.isNaN(d.getTime())) return DASH;
  return d.toLocaleString("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const capitalize = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);
