"use client";

import { setLocale, useLocale, useT } from "@/lib/i18n";

export function LocaleToggle({ className = "" }: { className?: string }) {
  const locale = useLocale();
  const t = useT();
  return (
    <button
      type="button"
      onClick={() => setLocale(locale === "vi" ? "en" : "vi")}
      aria-label={t("Chuyển sang tiếng Anh", "Switch to Vietnamese")}
      className={`inline-flex h-10 shrink-0 items-center justify-center rounded border border-[var(--border)] px-2.5 font-mono text-[13px] text-[var(--muted)] hover:bg-[var(--raised)] hover:text-[var(--text)] ${className}`}
    >
      {locale === "vi" ? "EN" : "VI"}
    </button>
  );
}
