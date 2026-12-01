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
import { errorMessage, getMe, type MeResponse } from "@/lib/api";
import { formatDate, formatVnd } from "@/lib/format";

const USAGE_LABELS: Record<string, string> = {
  analysis: "Phân tích",
  screening: "Quét lọc",
};

export default function AccountPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getMe()
      .then((response) => {
        if (!cancelled) setMe(response);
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

  return (
    <AppShell title="Tài khoản">
      <div className="flex flex-col gap-8">
        {error ? <ErrorNotice message={error} /> : null}
        {me === null && !error ? <p>Đang tải...</p> : null}

        {me ? (
          <>
            <section className="flex flex-col gap-3">
              <h2 className="text-lg font-semibold">Thông tin tài khoản</h2>
              <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                <div className="flex gap-2">
                  <dt className="font-medium">Email:</dt>
                  <dd>{me.account.email ?? "-"}</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Tên hiển thị:</dt>
                  <dd>{me.account.display_name ?? "-"}</dd>
                </div>
                {me.account.is_demo ? (
                  <div className="flex gap-2">
                    <dt className="font-medium">Loại tài khoản:</dt>
                    <dd>Demo</dd>
                  </div>
                ) : null}
              </dl>
            </section>

            <section className="flex flex-col gap-3">
              <h2 className="text-lg font-semibold">Gói sử dụng</h2>
              <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                <div className="flex gap-2">
                  <dt className="font-medium">Gói:</dt>
                  <dd>{me.plan.name}</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Giá:</dt>
                  <dd>
                    {me.plan.price_vnd === 0
                      ? "Miễn phí"
                      : formatVnd(me.plan.price_vnd)}
                  </dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Thời hạn gói:</dt>
                  <dd>{me.plan.duration_days} ngày</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="font-medium">Hiệu lực:</dt>
                  <dd>
                    {me.subscription
                      ? `Đến ${formatDate(me.subscription.valid_until)}`
                      : "Không có gói trả phí đang hiệu lực"}
                  </dd>
                </div>
              </dl>
            </section>

            <section className="flex flex-col gap-3">
              <h2 className="text-lg font-semibold">Hạn mức hôm nay</h2>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                      <th className="px-2 py-2 font-medium">Loại</th>
                      <th className="px-2 py-2 font-medium">Đã dùng</th>
                      <th className="px-2 py-2 font-medium">Giới hạn</th>
                      <th className="px-2 py-2 font-medium">Còn lại</th>
                      <th className="px-2 py-2 font-medium">Ngày</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(me.usage).map(([kind, usage]) => (
                      <tr
                        key={kind}
                        className="border-b border-zinc-200 dark:border-zinc-800"
                      >
                        <td className="px-2 py-2">{USAGE_LABELS[kind] ?? kind}</td>
                        <td className="px-2 py-2">{usage.used}</td>
                        <td className="px-2 py-2">{usage.limit}</td>
                        <td className="px-2 py-2">{usage.remaining}</td>
                        <td className="px-2 py-2">{usage.date}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <nav className="flex gap-3 text-sm">
              <Link
                href="/account/orders"
                className="rounded border border-zinc-300 px-4 py-2 dark:border-zinc-700"
              >
                Đơn hàng
              </Link>
              <Link
                href="/account/payments"
                className="rounded border border-zinc-300 px-4 py-2 dark:border-zinc-700"
              >
                Lịch sử thanh toán
              </Link>
              <Link
                href="/plans"
                className="rounded border border-zinc-300 px-4 py-2 dark:border-zinc-700"
              >
                Bảng giá
              </Link>
            </nav>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
