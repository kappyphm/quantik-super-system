"use client";

import { useT } from "@/lib/i18n";

export function LoadingText() {
  const t = useT();
  return <p>{t("Đang tải...", "Loading...")}</p>;
}
