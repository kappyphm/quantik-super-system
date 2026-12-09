"use client";

import { useT } from "@/lib/i18n";

/** Skeleton placeholder for content that is still loading; announces itself to screen readers. */
export function LoadingText({ lines = 3, className = "" }: { lines?: number; className?: string }) {
  const t = useT();
  return (
    <div role="status" aria-live="polite" className={`grid gap-2.5 ${className}`}>
      <span className="sr-only">{t("dang_tai")}</span>
      {Array.from({ length: lines }, (_, index) => (
        <span
          key={index}
          aria-hidden="true"
          className="skeleton h-3.5"
          style={{ width: `${index === lines - 1 ? 55 : 100 - index * 8}%` }}
        />
      ))}
    </div>
  );
}
