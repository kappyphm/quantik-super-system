"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";
import type { MeResponse } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useT } from "@/lib/i18n";

/** Days before the end of paid access when the reminder appears. */
const REMIND_DAYS = 3;
const DAY_MS = 86_400_000;

const never = () => () => {};
let openedAt = 0;
const clientNow = () => (openedAt ||= Date.now());

/** Tells the reader that paid access is about to end; `valid_until` covers every purchased term. */
export function ExpiryReminder({ me }: { me: MeResponse | null }) {
  const t = useT();
  const now = useSyncExternalStore(never, clientNow, () => 0);
  const until = me?.subscription?.valid_until;
  if (!until || !now) return null;
  const left = new Date(until).getTime() - now;
  if (!(left > 0 && left <= REMIND_DAYS * DAY_MS)) return null;
  return (
    <section className="panel flex flex-wrap items-center justify-between gap-3 px-5 py-4 max-[640px]:px-4" role="status">
      <p className="min-w-0 flex-1 basis-64 text-sm leading-[1.6]">{t("sap_het_han_goi", { plan: me.plan.name, time: formatDateTime(until) })}</p>
      <Link href="/plans" className="btn-primary">
        {t("gia_han_goi", { plan: me.plan.name })}
      </Link>
    </section>
  );
}

/** Shown when today's analysis requests are used up: what still works, when it resets, how to get more. */
export function AnalysisQuotaEnded({ me }: { me: MeResponse }) {
  const t = useT();
  const free = me.plan.price_vnd === 0;
  return (
    <section className="grid gap-3 rounded border border-[var(--accent)] p-4 text-sm leading-[1.7]" role="status">
      <p>
        <b className="font-semibold">{t("het_luot_phan_tich", { limit: me.usage.analysis?.limit ?? me.plan.analysis_quota })}</b>{" "}
        {t("het_luot_phan_tich_hint")} {free ? t("goi_pro_nhieu_luot_hon") : null}
      </p>
      {free ? (
        <Link href="/plans" className="btn-primary w-fit">
          {t("xem_goi_pro")}
        </Link>
      ) : null}
    </section>
  );
}
