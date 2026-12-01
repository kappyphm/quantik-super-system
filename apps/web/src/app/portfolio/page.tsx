"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  useRequireAuth,
} from "@/components/app-shell";
import {
  errorMessage,
  getMe,
  listOrders,
  type MeResponse,
  type Order,
} from "@/lib/api";
import { formatDate, formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

const USAGE_LABELS: Record<string, string> = {
  analysis: "Phân tích",
  screening: "Quét lọc",
};

export default function PortfolioPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    Promise.all([getMe(), listOrders()])
      .then(([meResponse, ordersResponse]) => {
        if (cancelled) return;
        setMe(meResponse);
        setOrders(ordersResponse.orders);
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

  const loading = (me === null || orders === null) && !error;

  return (
    <AppShell title="Danh mục">
      <div className="flex flex-col gap-8">
        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>Đang tải...</p> : null}

        {me ? (
          <>
            <section className="flex flex-col gap-3">
              <h2 className="text-lg font-semibold">Tài khoản</h2>
              <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                <div className="flex gap-2">
                  <dt className="font-medium">Email:</dt>
                  <dd>{me.account.email ?? "-"}</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Tên hiển thị:</dt>
                  <dd>{me.account.display_name ?? "-"}</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Gói hiện tại:</dt>
                  <dd>{me.plan.name}</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Hiệu lực:</dt>
                  <dd>
                    {me.subscription
                      ? `Đến ${formatDate(me.subscription.valid_until)}`
                      : "Không có gói trả phí đang hiệu lực"}
                  </dd>
                </div>
                {Object.entries(me.usage).map(([kind, usage]) => (
                  <div key={kind} className="flex gap-2">
                    <dt className="font-medium">
                      {USAGE_LABELS[kind] ?? kind} còn lại hôm nay:
                    </dt>
                    <dd>
                      {usage.remaining}/{usage.limit}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          </>
        ) : null}

        {orders !== null ? (
          <section className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">Đơn hàng</h2>
            {orders.length === 0 ? (
              <p>Chưa có đơn hàng nào.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                      <th className="px-2 py-2 font-medium">Mã tham chiếu</th>
                      <th className="px-2 py-2 font-medium">Gói</th>
                      <th className="px-2 py-2 font-medium">Số tiền</th>
                      <th className="px-2 py-2 font-medium">Trạng thái</th>
                      <th className="px-2 py-2 font-medium">Ngày tạo</th>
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
                        <td className="px-2 py-2">
                          {orderStatusLabel(order.status)}
                        </td>
                        <td className="px-2 py-2">
                          {formatDateTime(order.created_at)}
                        </td>
                        <td className="px-2 py-2">
                          <Link
                            href={`/orders/${order.id}`}
                            className="hover:underline"
                          >
                            Chi tiết
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        ) : null}
      </div>
    </AppShell>
  );
}
