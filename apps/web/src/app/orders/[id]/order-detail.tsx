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
        setNotice(t("payos_chua_duoc_cau_hinh_tren_he_thong"));
      } else {
        setNotice(`${t("trang_thai_thanh_toan")}: ${response.status}`);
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
      setNotice(t("don_hang_da_duoc_huy"));
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setCancelling(false);
    }
  }

  if (!ready) {
    return (
      <AppShell title={t("chi_tiet_don_hang")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("chi_tiet_don_hang")}>
      <div className="flex flex-col gap-6">
        {error ? <ErrorNotice message={error} /> : null}
        {notice ? (
          <p className="rounded border border-zinc-300 px-3 py-2 text-sm dark:border-zinc-700">
            {notice}
          </p>
        ) : null}
        {order === null && !error ? <p>{t("dang_tai")}</p> : null}

        {order ? (
          <>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <div className="flex gap-2">
                <dt className="font-medium">{t("ma_tham_chieu_2")}</dt>
                <dd>{order.reference_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("goi_2")}</dt>
                <dd>{order.plan_code}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("so_tien_2")}</dt>
                <dd>{formatVnd(order.amount_vnd)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("trang_thai_2")}</dt>
                <dd>{orderStatusLabel(order.status)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("ngay_tao_2")}</dt>
                <dd>{formatDateTime(order.created_at)}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="font-medium">{t("ngay_thanh_toan_2")}</dt>
                <dd>{formatDateTime(order.paid_at)}</dd>
              </div>
              {order.payos_order_code !== null ? (
                <div className="flex gap-2">
                  <dt className="font-medium">{t("ma_payos_2")}</dt>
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
                    {paying ? t("dang_tao_lien_ket") : t("thanh_toan_qua_payos")}
                  </button>
                  {!confirmCancel ? (
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(true)}
                      disabled={paying || cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 text-sm font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      {t("huy_don_hang")}
                    </button>
                  ) : null}
                </div>
                {confirmCancel ? (
                  <div className="flex flex-wrap items-center gap-3 text-sm">
                    <span>{t("huy_don_hang_nay")}</span>
                    <button
                      type="button"
                      onClick={onCancel}
                      disabled={cancelling}
                      className="rounded bg-red-700 px-4 py-2 font-medium text-white disabled:opacity-50"
                    >
                      {cancelling ? t("dang_huy") : t("xac_nhan_huy")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmCancel(false)}
                      disabled={cancelling}
                      className="rounded border border-zinc-300 px-4 py-2 font-medium disabled:opacity-50 dark:border-zinc-700"
                    >
                      {t("giu_lai")}
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div>
              <Link href="/account/orders" className="text-sm hover:underline">
                {t("quay_lai_danh_sach_don_hang")}
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
