"use client";

import { LoadingText } from "@/components/loading-text";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { PaymentResult, usePaymentReturn } from "./payment-result";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import { errorMessage, listOrders, type Order } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

export default function AccountOrdersPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const paymentReturn = usePaymentReturn();
  const onOrders = useCallback((next: Order[]) => setOrders(next), []);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    listOrders()
      .then((response) => {
        if (!cancelled) setOrders(response.orders);
      })
      .catch((err: unknown) => {
        if (!cancelled && !redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [ready, router]);

  if (!ready) {
    return (
      <AppShell title={t("don_hang")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("don_hang")}>
      <div className="flex flex-col gap-4">
        {paymentReturn ? (
          <PaymentResult result={paymentReturn} orders={orders} onOrders={onOrders} />
        ) : null}
        {error ? <ErrorNotice message={error} /> : null}
        {orders === null && !error ? <LoadingText /> : null}
        {orders !== null && orders.length === 0 ? (
          <p>{t("chua_co_don_hang_nao")}</p>
        ) : null}
        {orders !== null && orders.length > 0 ? (
          <div className="panel data-table" tabIndex={0} role="region" aria-label={t("don_hang")}>
            <table>
              <thead>
                <tr>
                  <th>{t("ma_tham_chieu")}</th>
                  <th>{t("goi")}</th>
                  <th>{t("so_tien")}</th>
                  <th>{t("trang_thai")}</th>
                  <th>{t("ngay_tao")}</th>
                  <th>{t("ngay_thanh_toan")}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr
                    key={order.id}
                  >
                    <td>{order.reference_code}</td>
                    <td>{order.plan_code}</td>
                    <td>{formatVnd(order.amount_vnd)}</td>
                    <td>{orderStatusLabel(order.status)}</td>
                    <td>{formatDateTime(order.created_at)}</td>
                    <td>{formatDateTime(order.paid_at)}</td>
                    <td>
                      <Link href={`/orders/${order.id}`} className="text-link">
                        {t("chi_tiet")}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
