import { currentLocale, numberLocale } from "@/lib/i18n";

function locale() {
  return numberLocale(currentLocale());
}

/** Price in VND, no decimals. */
export function formatPrice(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "-";
  return Math.round(value).toLocaleString(locale());
}

/** Ratio as a percentage with an explicit sign, e.g. 0.0123 → "+1,2%". */
export function formatSignedPct(value: number | null | undefined, digits = 1): string {
  if (value == null || Number.isNaN(value)) return "-";
  const text = (value * 100).toLocaleString(locale(), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: "exceptZero",
  });
  return `${text}%`;
}

/** Ratio as a percentage without sign, e.g. 0.251 → "25%". */
export function formatPct(value: number | null | undefined, digits = 0): string {
  if (value == null || Number.isNaN(value)) return "-";
  return `${(value * 100).toLocaleString(locale(), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}%`;
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value == null || Number.isNaN(value)) return "-";
  return value.toLocaleString(locale(), { minimumFractionDigits: 0, maximumFractionDigits: digits });
}
