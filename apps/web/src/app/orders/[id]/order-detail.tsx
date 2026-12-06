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
import { useT } from "@/lib/i18n";
import { formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

export default function OrderDetail({ id }: { id: string }) {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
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
        setNotice(t("PayOS chưa được cấu hình trên hệ thống.", "PayOS is not configured on the system."));
      } else {
        setNotice(`${t("Trạng thái thanh toán", "Payment status")}: ${response.status}`);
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
      setNotice(t("Đơn hàng đã được huỷ.", "The order has been cancelled."));
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setCancelling(false);
    }
  }

  if (!ready) {
    return (
      <AppShell title={t("Chi tiết đơn hàng", "Order details")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("Chi tiết đơn hàng", "Order details")}>
      <div className="flex flex-col gap-6">
        {error ? <ErrorNotice message={error} /> : null}
        {notice ? (
          <p className="rounded border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700">
            {notice}
          </p>
        ) : null}
        {order === null && !error ? <p>{t("Đang tải...", "Loading...")}</p> : null}

        {order ? (
          <>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">{t("Mã tham chiếu:", "Reference:")}</dt>
                <dd>{order.reference_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Gói:", "Plan:")}</dt>
                <dd>{order.plan_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Số tiền:", "Amount:")}</dt>
                <dd>{formatVnd(order.amount_vnd)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Trạng thái:", "Status:")}</dt>
                <dd>{orderStatusLabel(order.status)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Ngày tạo:", "Created:")}</dt>
                <dd>{formatDateTime(order.created_at)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("Ngày thanh toán:", "Paid:")}</dt>
                <dd>{formatDateTime(order.paid_at)}</dd>
              </div>
              {order.payos_order_code !== null ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("Mã PayOS:", "PayOS code:")}</dt>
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
                    {paying ? t("Đang tạo liên kết...", "Creating link...") : t("Thanh toán qua PayOS", "Pay with PayOS")}
                  </button>
                  {!confirmCancel ? (
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(true)}
                      disabled={paying || cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 text-sm font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      {t("Huỷ đơn hàng", "Cancel order")}
                    </button>
                  ) : null}
                </div>
                {confirmCancel ? (
                  <div className="flex flex-wrap items-center gap-3 text-sm">
                    <span>{t("Huỷ đơn hàng này?", "Cancel this order?")}</span>
                    <button
                      type="button"
                      onClick={onCancel}
                      disabled={cancelling}
                      className="rounded bg-red-700 px-4 py-2 font-medium text-white disabled:opacity-50"
                    >
                      {cancelling ? t("Đang huỷ...", "Cancelling...") : t("Xác nhận huỷ", "Confirm cancel")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(false)}
                      disabled={cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      {t("Giữ lại", "Keep")}
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div>
              <Link href="/account/orders" className="text-sm hover:underline">
                {t("Quay lại danh sách đơn hàng", "Back to orders")}
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
