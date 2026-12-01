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
  deletePortfolioPosition,
  errorMessage,
  getMe,
  getPortfolio,
  listOrders,
  putPortfolio,
  type MeResponse,
  type Order,
  type PortfolioPosition,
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
  const [positions, setPositions] = useState<PortfolioPosition[] | null>(null);
  const [totalCostBasis, setTotalCostBasis] = useState(0);
  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [avgCost, setAvgCost] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    Promise.all([getMe(), listOrders(), getPortfolio()])
      .then(([meResponse, ordersResponse, portfolioResponse]) => {
        if (cancelled) return;
        setMe(meResponse);
        setOrders(ordersResponse.orders);
        setPositions(portfolioResponse.positions);
        setTotalCostBasis(portfolioResponse.total_cost_basis_vnd);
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

  const loading = (me === null || orders === null || positions === null) && !error;

  async function handleAddPosition(event: React.FormEvent) {
    event.preventDefault();
    if (positions === null) return;
    const qty = Number.parseInt(quantity, 10);
    const cost = Number.parseInt(avgCost || "0", 10);
    const code = symbol.trim().toUpperCase();
    if (!code || !Number.isFinite(qty) || qty <= 0 || !Number.isFinite(cost) || cost < 0) {
      setError("Nhập mã, số lượng dương và giá vốn trung bình hợp lệ.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const next = [
        ...positions
          .filter((position) => position.symbol !== code)
          .map((position) => ({
            symbol: position.symbol,
            quantity: position.quantity,
            avg_cost_vnd: position.avg_cost_vnd,
            note: position.note,
          })),
        { symbol: code, quantity: qty, avg_cost_vnd: cost, note: null },
      ];
      const response = await putPortfolio(next);
      setPositions(response.positions);
      setTotalCostBasis(response.total_cost_basis_vnd);
      setSymbol("");
      setQuantity("");
      setAvgCost("");
    } catch (err: unknown) {
      if (!redirectIfAuthError(err, router)) {
        setError(errorMessage(err));
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleRemovePosition(code: string) {
    setSaving(true);
    setError(null);
    try {
      const response = await deletePortfolioPosition(code);
      setPositions(response.positions);
      setTotalCostBasis(response.total_cost_basis_vnd);
    } catch (err: unknown) {
      if (!redirectIfAuthError(err, router)) {
        setError(errorMessage(err));
      }
    } finally {
      setSaving(false);
    }
  }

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

        {positions !== null ? (
          <section className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">Vị thế nắm giữ</h2>
            {positions.length === 0 ? (
              <p>Chưa có vị thế nào. Thêm mã bạn đang nắm giữ ở biểu mẫu bên dưới.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                      <th className="px-2 py-2 font-medium">Mã</th>
                      <th className="px-2 py-2 font-medium">Số lượng</th>
                      <th className="px-2 py-2 font-medium">Giá vốn TB</th>
                      <th className="px-2 py-2 font-medium">Tổng vốn</th>
                      <th className="px-2 py-2 font-medium">Ghi chú</th>
                      <th className="px-2 py-2 font-medium"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {positions.map((position) => (
                      <tr
                        key={position.id}
                        className="border-b border-zinc-200 dark:border-zinc-800"
                      >
                        <td className="px-2 py-2 font-medium">
                          <Link href={`/analysis?symbol=${position.symbol}`} className="hover:underline">
                            {position.symbol}
                          </Link>
                        </td>
                        <td className="px-2 py-2">{position.quantity.toLocaleString("vi-VN")}</td>
                        <td className="px-2 py-2">{formatVnd(position.avg_cost_vnd)}</td>
                        <td className="px-2 py-2">{formatVnd(position.cost_basis_vnd)}</td>
                        <td className="px-2 py-2">{position.note ?? "-"}</td>
                        <td className="px-2 py-2">
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleRemovePosition(position.symbol)}
                            className="hover:underline disabled:opacity-50"
                          >
                            Xoá
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="text-sm">
              Tổng vốn đã bỏ: <span className="font-semibold">{formatVnd(totalCostBasis)}</span>
            </p>
            <form onSubmit={handleAddPosition} className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-sm">
                Mã cổ phiếu
                <input
                  value={symbol}
                  onChange={(event) => setSymbol(event.target.value)}
                  placeholder="FPT"
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 uppercase dark:border-zinc-700"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Số lượng
                <input
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                  inputMode="numeric"
                  placeholder="100"
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 dark:border-zinc-700"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Giá vốn trung bình (VND)
                <input
                  value={avgCost}
                  onChange={(event) => setAvgCost(event.target.value)}
                  inputMode="numeric"
                  placeholder="120000"
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 dark:border-zinc-700"
                />
              </label>
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                {saving ? "Đang lưu..." : "Thêm vị thế"}
              </button>
            </form>
          </section>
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
