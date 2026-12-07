"use client";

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
        {payments === null && !error ? <p>{t("dang_tai")}</p> : null}
        {payments !== null && payments.length === 0 ? (
          <p>{t("chua_co_thanh_toan_nao")}</p>
        ) : null}
        {payments !== null && payments.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                  <th className="px-2 py-2 font-medium">{t("ma_tham_chieu")}</th>
                  <th className="px-2 py-2 font-medium">{t("goi")}</th>
                  <th className="px-2 py-2 font-medium">{t("so_tien")}</th>
                  <th className="px-2 py-2 font-medium">{t("ma_payos")}</th>
                  <th className="px-2 py-2 font-medium">{t("ngay_thanh_toan")}</th>
                  <th className="px-2 py-2 font-medium"></th>
                </tr>
              </thead>
              <tbody>
                {payments.map((order) => (
                  <tr
                    key={order.id}
                    className="border-b border-zinc-200 dark:border-zinc-800"
                  >
                    <td className="px-2 py-2">{order.reference_code}</td>
                    <td className="px-2 py-2">{order.plan_code}</td>
                    <td className="px-2 py-2">{formatVnd(order.amount_vnd)}</td>
                    <td className="px-2 py-2">{order.payos_order_code ?? "-"}</td>
                    <td className="px-2 py-2">{formatDateTime(order.paid_at)}</td>
                    <td className="px-2 py-2">
                      <Link href={`/orders/${order.id}`} className="hover:underline">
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
