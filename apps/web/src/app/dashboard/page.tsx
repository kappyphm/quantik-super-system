"use client";

import { AppShell } from "@/components/app-shell";
import { Dashboard } from "@/components/dashboard/dashboard";
import { useT } from "@/lib/i18n";

export default function DashboardPage() {
  const t = useT();
  return (
    <AppShell title={t("dashboard")}>
      <Dashboard />
    </AppShell>
  );
}
