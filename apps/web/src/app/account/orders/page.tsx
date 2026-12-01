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
import { formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

export default function AccountOrdersPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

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
      <AppShell title="Đơn hàng">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title="Đơn hàng">
      <div className="flex flex-col gap-4">
        {error ? <ErrorNotice message={error} /> : null}
        {orders === null && !error ? <p>Đang tải...</p> : null}
        {orders !== null && orders.length === 0 ? (
          <p>Chưa có đơn hàng nào.</p>
        ) : null}
        {orders !== null && orders.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                  <th className="px-2 py-2 font-medium">Mã tham chiếu</th>
                  <th className="px-2 py-2 font-medium">Gói</th>
                  <th className="px-2 py-2 font-medium">Số tiền</th>
                  <th className="px-2 py-2 font-medium">Trạng thái</th>
                  <th className="px-2 py-2 font-medium">Ngày tạo</th>
                  <th className="px-2 py-2 font-medium">Ngày thanh toán</th>
                  <th className="px-2 py-2 font-medium"></th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr
                    key={order.id}
                    className="border-b border-zinc-200 dark:border-zinc-800"
                  >
                    <td className="px-2 py-2">{order.reference_code}</td>
                    <td className="px-2 py-2">{order.plan_code}</td>
                    <td className="px-2 py-2">{formatVnd(order.amount_vnd)}</td>
                    <td className="px-2 py-2">{orderStatusLabel(order.status)}</td>
                    <td className="px-2 py-2">{formatDateTime(order.created_at)}</td>
                    <td className="px-2 py-2">{formatDateTime(order.paid_at)}</td>
                    <td className="px-2 py-2">
                      <Link href={`/orders/${order.id}`} className="hover:underline">
                        Chi tiết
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
