"use client";

import { LoadingText } from "@/components/loading-text";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import { errorMessage, listOrders, type Order } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { formatDateTime, formatVnd } from "@/lib/format";

export default function AccountPaymentsPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const [payments, setPayments] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    listOrders()
      .then((response) => {
        if (!cancelled) {
          setPayments(response.orders.filter((order) => order.paid_at !== null));
        }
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
      <AppShell title={t("lich_su_thanh_toan")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("lich_su_thanh_toan")}>
      <div className="flex flex-col gap-4">
        {error ? <ErrorNotice message={error} /> : null}
        {payments === null && !error ? <LoadingText /> : null}
        {payments !== null && payments.length === 0 ? (
          <p>{t("chua_co_thanh_toan_nao")}</p>
        ) : null}
        {payments !== null && payments.length > 0 ? (
          <div className="panel data-table" tabIndex={0} role="region" aria-label={t("lich_su_thanh_toan")}>
            <table>
              <thead>
                <tr>
                  <th>{t("ma_tham_chieu")}</th>
                  <th>{t("goi")}</th>
                  <th>{t("so_tien")}</th>
                  <th>{t("ma_payos")}</th>
                  <th>{t("ngay_thanh_toan")}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {payments.map((order) => (
                  <tr
                    key={order.id}
                  >
                    <td>{order.reference_code}</td>
                    <td>{order.plan_code}</td>
                    <td>{formatVnd(order.amount_vnd)}</td>
                    <td>{order.payos_order_code ?? "-"}</td>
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
