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
import {
  cancelOrder,
  createPayosLink,
  errorMessage,
  getOrder,
  type Order,
} from "@/lib/api";
import { formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

export default function OrderDetail({ id }: { id: string }) {
  const router = useRouter();
  const ready = useRequireAuth();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [paying, setPaying] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getOrder(id)
      .then((response) => {
        if (!cancelled) setOrder(response);
      })
      .catch((err: unknown) => {
        if (!cancelled && !redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [ready, id, router]);

  async function onPay() {
    if (!order) return;
    setError(null);
    setNotice(null);
    setPaying(true);
    try {
      const response = await createPayosLink(order.id);
      if (response.checkout_url) {
        window.location.href = response.checkout_url;
        return;
      }
      if (response.status === "payos_not_configured") {
        setNotice("PayOS chưa được cấu hình trên hệ thống.");
      } else {
        setNotice(`Trạng thái thanh toán: ${response.status}`);
      }
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setPaying(false);
    }
  }

  async function onCancel() {
    if (!order) return;
    setError(null);
    setNotice(null);
    setCancelling(true);
    try {
      const response = await cancelOrder(order.id);
      setOrder(response);
      setConfirmCancel(false);
      setNotice("Đơn hàng đã được huỷ.");
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setCancelling(false);
    }
  }

  if (!ready) {
    return (
      <AppShell title="Chi tiết đơn hàng">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title="Chi tiết đơn hàng">
      <div className="flex flex-col gap-6">
        {error ? <ErrorNotice message={error} /> : null}
        {notice ? (
          <p className="rounded border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700">
            {notice}
          </p>
        ) : null}
        {order === null && !error ? <p>Đang tải...</p> : null}

        {order ? (
          <>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">Mã tham chiếu:</dt>
                <dd>{order.reference_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Gói:</dt>
                <dd>{order.plan_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Số tiền:</dt>
                <dd>{formatVnd(order.amount_vnd)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Trạng thái:</dt>
                <dd>{orderStatusLabel(order.status)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Ngày tạo:</dt>
                <dd>{formatDateTime(order.created_at)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">Ngày thanh toán:</dt>
                <dd>{formatDateTime(order.paid_at)}</dd>
              </div>
              {order.payos_order_code !== null ? (
                <div className="flex gap-2">
                  <dt className="font-medium">Mã PayOS:</dt>
                  <dd>{order.payos_order_code}</dd>
                </div>
              ) : null}
            </dl>

            {order.status === "pending" ? (
              <div className="flex flex-col gap-3">
                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={onPay}
                    disabled={paying || cancelling}
                    className="rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
                  >
                    {paying ? "Đang tạo liên kết..." : "Thanh toán qua PayOS"}
                  </button>
                  {!confirmCancel ? (
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(true)}
                      disabled={paying || cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 text-sm font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      Huỷ đơn hàng
                    </button>
                  ) : null}
                </div>
                {confirmCancel ? (
                  <div className="flex flex-wrap items-center gap-3 text-sm">
                    <span>Huỷ đơn hàng này?</span>
                    <button
                      type="button"
                      onClick={onCancel}
                      disabled={cancelling}
                      className="rounded bg-red-700 px-4 py-2 font-medium text-white disabled:opacity-50"
                    >
                      {cancelling ? "Đang huỷ..." : "Xác nhận huỷ"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(false)}
                      disabled={cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      Giữ lại
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div>
              <Link href="/account/orders" className="text-sm hover:underline">
                Quay lại danh sách đơn hàng
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
