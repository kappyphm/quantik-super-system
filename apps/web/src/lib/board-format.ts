import { currentLocale, numberLocale } from "./i18n";

type Quote = number | null;

export const format = (value: Quote, digits = 2) =>
  value === null
    ? "—"
    : value.toLocaleString(numberLocale(currentLocale()), { minimumFractionDigits: digits, maximumFractionDigits: digits });

export const signed = (value: Quote) => (value === null ? "—" : `${value > 0 ? "+" : ""}${format(value)}%`);

export const tone = (value: Quote) =>
  value === null ? "muted" : value > 0 ? "positive" : value < 0 ? "negative" : "neutral";
