"use client";

import Link from "next/link";
import { AppShell } from "@/components/app-shell";
import { useT } from "@/lib/i18n";

export function NotFoundView() {
  const t = useT();
  return (
    <AppShell title={t("khong_tim_thay_trang")} description={t("khong_tim_thay_trang_mo_ta")}>
      <div className="flex flex-wrap gap-2.5">
        <Link href="/dashboard" className="btn-primary">
          {t("mo_bang_dien")}
        </Link>
        <Link href="/" className="btn-secondary">
          {t("ve_trang_chu")}
        </Link>
      </div>
    </AppShell>
  );
}

export function PageErrorView({ onRetry }: { onRetry: () => void }) {
  const t = useT();
  return (
    <AppShell title={t("trang_gap_su_co")} description={t("trang_gap_su_co_mo_ta")}>
      <div className="flex flex-wrap gap-2.5">
        <button type="button" className="btn-primary" onClick={onRetry}>
          {t("tai_lai")}
        </button>
        <Link href="/account/orders" className="btn-secondary">
          {t("lich_su_don_hang")}
        </Link>
      </div>
    </AppShell>
  );
}
