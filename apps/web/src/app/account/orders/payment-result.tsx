"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { CircleCheck, CircleX } from "lucide-react";
import { getMe, listOrders, type MeResponse, type Order } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useT } from "@/lib/i18n";

const POLL_MS = 3000;
const MAX_POLLS = 20;

function subscribe() {
  return () => {};
}

function readSearch() {
  return window.location.search;
}

export type PaymentReturn = { orderCode: number | null; cancelled: boolean };

/** Reads the query PayOS appends when it sends the user back; null when this is a normal visit. */
export function usePaymentReturn(): PaymentReturn | null {
  const search = useSyncExternalStore(subscribe, readSearch, () => "");
  if (!search) return null;
  const params = new URLSearchParams(search);
  if (!params.has("orderCode") && !params.has("status") && !params.has("cancel")) return null;
  const code = Number(params.get("orderCode"));
  return {
    orderCode: Number.isFinite(code) && code > 0 ? code : null,
    cancelled: params.get("cancel") === "true" || params.get("status") === "CANCELLED",
  };
}

/**
 * Result screen after PayOS. Success is only shown once the server reports the order
 * as paid; the query string alone is never trusted.
 */
export function PaymentResult({
  result,
  orders,
  onOrders,
}: {
  result: PaymentReturn;
  orders: Order[] | null;
  onOrders: (orders: Order[]) => void;
}) {
  const t = useT();
  const router = useRouter();
  const [polls, setPolls] = useState(0);
  const [me, setMe] = useState<MeResponse | null>(null);
  const [hidden, setHidden] = useState(false);
  const order =
    result.orderCode == null ? null : (orders?.find((item) => item.payos_order_code === result.orderCode) ?? null);
  const paid = order?.status === "paid";
  const waiting = !result.cancelled && !paid && polls < MAX_POLLS;

  useEffect(() => {
    if (!waiting || orders === null) return;
    const timer = setTimeout(() => {
      listOrders()
        .then((response) => onOrders(response.orders))
        .catch(() => undefined)
        .finally(() => setPolls((value) => value + 1));
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [waiting, polls, orders, onOrders]);

  useEffect(() => {
    if (!paid) return;
    let cancelled = false;
    getMe()
      .then((response) => {
        if (!cancelled) setMe(response);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [paid]);

  function dismiss() {
    setHidden(true);
    router.replace("/account/orders");
  }

  if (hidden) return null;

  if (result.cancelled) {
    return (
      <section className="panel motion-pop flex flex-wrap items-start gap-4 p-5" role="status">
        <CircleX size={28} className="shrink-0 text-[var(--neutral)]" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-semibold">{t("thanh_toan_da_huy")}</h2>
          <p className="mt-1 text-sm leading-[1.7] text-[var(--muted)]">{t("thanh_toan_da_huy_mo_ta")}</p>
          <div className="mt-4 flex flex-wrap gap-2.5">
            {order ? (
              <Link href={`/orders/${order.id}`} className="btn-primary">
                {t("thanh_toan_lai")}
              </Link>
            ) : null}
            <button type="button" className="btn-secondary" onClick={dismiss}>
              {t("dong")}
            </button>
          </div>
        </div>
      </section>
    );
  }

  if (paid) {
    return (
      <section
        className="panel motion-pop relative overflow-hidden p-6"
        role="status"
        style={{ borderColor: "var(--positive)" }}
      >
        <div className="q-success-glow" aria-hidden="true" />
        <div className="relative flex flex-wrap items-start gap-4">
          <CircleCheck size={36} className="q-success-icon shrink-0 text-[var(--positive)]" aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <h2 className="text-[22px] font-semibold">{t("goi_da_kich_hoat")}</h2>
            <p className="mt-1 leading-[1.7] text-[var(--muted)]">
              {me?.subscription
                ? t("goi_da_kich_hoat_den", {
                    plan: me.plan.name,
                    date: formatDate(me.subscription.valid_until),
                  })
                : t("goi_da_kich_hoat_mo_ta")}
            </p>
            <div className="mt-4 flex flex-wrap gap-2.5">
              <Link href="/analysis" className="btn-primary">
                {t("phan_tich_ngay")} ↗
              </Link>
              <Link href="/screener" className="btn-secondary">
                {t("quet_toan_san")}
              </Link>
              <button type="button" className="btn-secondary" onClick={dismiss}>
                {t("dong")}
              </button>
            </div>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="panel motion-pop p-5" role="status" aria-live="polite">
      <p className="flex items-center gap-2.5 font-medium">
        {waiting ? <span className="live-dot" aria-hidden="true" /> : null}
        {waiting ? t("dang_xac_nhan_thanh_toan") : t("chua_nhan_duoc_xac_nhan")}
      </p>
      {waiting ? (
        <div className="progress-track mt-4" aria-hidden="true">
          <span />
        </div>
      ) : null}
      <p className="mt-3 text-sm leading-[1.7] text-[var(--muted)]">
        {waiting ? t("dang_xac_nhan_thanh_toan_mo_ta") : t("chua_nhan_duoc_xac_nhan_mo_ta")}
      </p>
      {!waiting ? (
        <div className="mt-4 flex flex-wrap gap-2.5">
          <button type="button" className="btn-secondary" onClick={() => setPolls(0)}>
            {t("kiem_tra_lai")}
          </button>
          <button type="button" className="btn-secondary" onClick={dismiss}>
            {t("dong")}
          </button>
        </div>
      ) : null}
    </section>
  );
}
