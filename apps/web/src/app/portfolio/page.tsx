"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import {
  deletePortfolioPosition,
  errorMessage,
  getMarketCandles,
  getMarketLatest,
  getMe,
  getPortfolio,
  listOrders,
  putPortfolio,
  type MarketCandle,
  type MarketQuote,
  type MeResponse,
  type Order,
  type PortfolioPosition,
} from "@/lib/api";
import { formatDate, formatDateTime, formatVnd, orderStatusLabel } from "@/lib/format";

// Provider quotes VN equity prices in thousand VND; portfolio cost basis is VND.
const PRICE_TO_VND = 1000;

const USAGE_LABELS: Record<string, string> = {
  analysis: "Phân tích",
  screening: "Quét lọc",
};

interface ValuePoint {
  date: string;
  value: number;
}

function buildValueSeries(
  positions: PortfolioPosition[],
  candlesBySymbol: Record<string, MarketCandle[]>,
): ValuePoint[] {
  const held = positions.filter((position) => candlesBySymbol[position.symbol]?.length);
  if (held.length === 0) return [];
  const startDate = held
    .map((position) => candlesBySymbol[position.symbol][0].date)
    .sort()
    .at(-1) as string;
  const dates = new Set<string>();
  for (const position of held) {
    for (const candle of candlesBySymbol[position.symbol]) {
      if (candle.date >= startDate) dates.add(candle.date);
    }
  }
  const sortedDates = [...dates].sort();
  const lastClose: Record<string, number> = {};
  const indexBySymbol: Record<string, number> = {};
  for (const position of held) {
    indexBySymbol[position.symbol] = 0;
    lastClose[position.symbol] = candlesBySymbol[position.symbol][0].close * PRICE_TO_VND;
  }
  const points: ValuePoint[] = [];
  for (const date of sortedDates) {
    let value = 0;
    for (const position of held) {
      const candles = candlesBySymbol[position.symbol];
      let index = indexBySymbol[position.symbol];
      while (index < candles.length && candles[index].date <= date) {
        lastClose[position.symbol] = candles[index].close * PRICE_TO_VND;
        index += 1;
      }
      indexBySymbol[position.symbol] = index;
      value += position.quantity * lastClose[position.symbol];
    }
    points.push({ date, value });
  }
  return points;
}

function seriesStats(points: ValuePoint[]) {
  if (points.length < 2) return null;
  const first = points[0].value;
  const last = points[points.length - 1].value;
  let peak = first;
  let maxDrawdown = 0;
  for (const point of points) {
    peak = Math.max(peak, point.value);
    if (peak > 0) maxDrawdown = Math.max(maxDrawdown, (peak - point.value) / peak);
  }
  return {
    periodReturnPct: first > 0 ? ((last / first) - 1) * 100 : 0,
    maxDrawdownPct: maxDrawdown * 100,
    sessions: points.length,
  };
}

function formatPct(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export default function PortfolioPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [positions, setPositions] = useState<PortfolioPosition[] | null>(null);
  const [totalCostBasis, setTotalCostBasis] = useState(0);
  const [quotes, setQuotes] = useState<Record<string, MarketQuote>>({});
  const [quoteErrors, setQuoteErrors] = useState<string[]>([]);
  const [candlesBySymbol, setCandlesBySymbol] = useState<Record<string, MarketCandle[]>>({});
  const [marketLoading, setMarketLoading] = useState(false);
  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [avgCost, setAvgCost] = useState("");
  const [simSymbol, setSimSymbol] = useState("");
  const [simAction, setSimAction] = useState<"buy" | "sell">("buy");
  const [simQuantity, setSimQuantity] = useState("");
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

  useEffect(() => {
    if (positions === null || positions.length === 0) return;
    let cancelled = false;
    setMarketLoading(true);
    const symbols = positions.map((position) => position.symbol);
    getMarketLatest(symbols)
      .then((response) => {
        if (cancelled) return;
        const next: Record<string, MarketQuote> = {};
        for (const quote of response.quotes) next[quote.symbol] = quote;
        setQuotes(next);
        setQuoteErrors(response.errors.map((item) => item.symbol));
      })
      .catch(() => {
        if (!cancelled) setQuoteErrors(symbols);
      })
      .finally(() => {
        if (!cancelled) setMarketLoading(false);
      });
    Promise.all(
      symbols.map((code) =>
        getMarketCandles(code)
          .then((response) => [code, response.candles] as const)
          .catch(() => [code, [] as MarketCandle[]] as const),
      ),
    ).then((entries) => {
      if (cancelled) return;
      const next: Record<string, MarketCandle[]> = {};
      for (const [code, candles] of entries) next[code] = candles;
      setCandlesBySymbol(next);
    });
    return () => {
      cancelled = true;
    };
  }, [positions]);

  const loading = (me === null || orders === null || positions === null) && !error;

  const valued = useMemo(() => {
    if (positions === null) return [];
    return positions.map((position) => {
      const quote = quotes[position.symbol];
      const currentValue = quote ? position.quantity * quote.close * PRICE_TO_VND : null;
      const pnl = currentValue !== null ? currentValue - position.cost_basis_vnd : null;
      const pnlPct =
        pnl !== null && position.cost_basis_vnd > 0
          ? (pnl / position.cost_basis_vnd) * 100
          : null;
      return { position, quote, currentValue, pnl, pnlPct };
    });
  }, [positions, quotes]);

  const totalCurrentValue = valued.reduce(
    (sum, row) => sum + (row.currentValue ?? 0),
    0,
  );
  const totalPnl = totalCurrentValue - totalCostBasis;
  const totalPnlPct = totalCostBasis > 0 ? (totalPnl / totalCostBasis) * 100 : 0;
  const hasQuotes = valued.some((row) => row.currentValue !== null);

  const series = useMemo(
    () => (positions ? buildValueSeries(positions, candlesBySymbol) : []),
    [positions, candlesBySymbol],
  );
  const stats = useMemo(() => seriesStats(series), [series]);

  const chart = useMemo(() => {
    if (series.length < 2) return null;
    const width = 640;
    const height = 160;
    const min = Math.min(...series.map((point) => point.value));
    const max = Math.max(...series.map((point) => point.value));
    const range = max - min || 1;
    const coords = series.map((point, index) => {
      const x = (index / (series.length - 1)) * width;
      const y = height - ((point.value - min) / range) * (height - 8) - 4;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return { width, height, points: coords.join(" ") };
  }, [series]);

  const simulation = useMemo(() => {
    const code = simSymbol.trim().toUpperCase();
    const qty = Number.parseInt(simQuantity, 10);
    if (!code || !Number.isFinite(qty) || qty <= 0 || positions === null) return null;
    const quote = quotes[code];
    if (!quote) return { error: `Chưa có giá hiện tại cho mã ${code}.` };
    const existing = positions.find((position) => position.symbol === code);
    const currentQty = existing?.quantity ?? 0;
    const currentCost = existing?.avg_cost_vnd ?? 0;
    if (simAction === "sell" && qty > currentQty) {
      return { error: `Chỉ đang nắm giữ ${currentQty.toLocaleString("vi-VN")} cổ phiếu ${code}.` };
    }
    const nextQty = simAction === "buy" ? currentQty + qty : currentQty - qty;
    const nextAvgCost =
      simAction === "buy" && nextQty > 0
        ? Math.round((currentQty * currentCost + qty * quote.close * PRICE_TO_VND) / nextQty)
        : currentCost;
    const nextValue = nextQty * quote.close * PRICE_TO_VND;
    const nextTotalValue =
      totalCurrentValue - currentQty * quote.close * PRICE_TO_VND + nextValue;
    return {
      code,
      price: quote.close * PRICE_TO_VND,
      currentQty,
      nextQty,
      nextAvgCost,
      nextValue,
      nextWeightPct: nextTotalValue > 0 ? (nextValue / nextTotalValue) * 100 : 0,
      nextTotalValue,
    };
  }, [simSymbol, simQuantity, simAction, positions, quotes, totalCurrentValue]);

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

  if (!ready) {
    return (
      <AppShell title="Danh mục">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title="Danh mục">
      <div className="flex flex-col gap-8">
        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>Đang tải...</p> : null}

        {me ? (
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
        ) : null}

        {positions !== null ? (
          <section className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">Vị thế nắm giữ</h2>
            {positions.length === 0 ? (
              <p>Chưa có vị thế nào. Thêm mã bạn đang nắm giữ ở biểu mẫu bên dưới.</p>
            ) : (
              <>
                {marketLoading ? <p className="text-sm">Đang lấy giá thị trường...</p> : null}
                {quoteErrors.length > 0 ? (
                  <p className="text-sm">
                    Chưa lấy được giá cho: {quoteErrors.join(", ")}.
                  </p>
                ) : null}
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-zinc-300 text-left dark:border-zinc-700">
                        <th className="px-2 py-2 font-medium">Mã</th>
                        <th className="px-2 py-2 font-medium">Số lượng</th>
                        <th className="px-2 py-2 font-medium">Giá vốn TB</th>
                        <th className="px-2 py-2 font-medium">Giá hiện tại</th>
                        <th className="px-2 py-2 font-medium">Giá trị hiện tại</th>
                        <th className="px-2 py-2 font-medium">Lãi/lỗ</th>
                        <th className="px-2 py-2 font-medium">Tỷ trọng</th>
                        <th className="px-2 py-2 font-medium">Ghi chú</th>
                        <th className="px-2 py-2 font-medium"></th>
                      </tr>
                    </thead>
                    <tbody>
                      {valued.map(({ position, quote, currentValue, pnl, pnlPct }) => (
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
                          <td className="px-2 py-2">
                            {quote ? (
                              <>
                                {formatVnd(Math.round(quote.close * PRICE_TO_VND))}
                                <span className="block text-xs">
                                  {formatPct(quote.change_pct)} ({formatDate(quote.date)})
                                </span>
                              </>
                            ) : (
                              "-"
                            )}
                          </td>
                          <td className="px-2 py-2">
                            {currentValue !== null ? formatVnd(Math.round(currentValue)) : "-"}
                          </td>
                          <td className="px-2 py-2">
                            {pnl !== null ? (
                              <>
                                {formatVnd(Math.round(pnl))}
                                {pnlPct !== null ? (
                                  <span className="block text-xs">{formatPct(pnlPct)}</span>
                                ) : null}
                              </>
                            ) : (
                              "-"
                            )}
                          </td>
                          <td className="px-2 py-2">
                            {currentValue !== null && totalCurrentValue > 0
                              ? `${((currentValue / totalCurrentValue) * 100).toFixed(1)}%`
                              : "-"}
                          </td>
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
                <p className="text-sm">
                  Tổng vốn đã bỏ: <span className="font-semibold">{formatVnd(totalCostBasis)}</span>
                  {hasQuotes ? (
                    <>
                      {" · "}Giá trị hiện tại:{" "}
                      <span className="font-semibold">{formatVnd(Math.round(totalCurrentValue))}</span>
                      {" · "}Lãi/lỗ chưa thực hiện:{" "}
                      <span className="font-semibold">
                        {formatVnd(Math.round(totalPnl))} ({formatPct(totalPnlPct)})
                      </span>
                    </>
                  ) : null}
                </p>
              </>
            )}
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

        {positions !== null && positions.length > 0 ? (
          <section className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">Mô phỏng danh mục</h2>
            {chart ? (
              <>
                <svg
                  viewBox={`0 0 ${chart.width} ${chart.height}`}
                  className="w-full max-w-2xl text-emerald-600 dark:text-emerald-400"
                  role="img"
                  aria-label="Đường giá trị danh mục theo phiên"
                >
                  <polyline
                    points={chart.points}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.5"
                  />
                </svg>
                {stats ? (
                  <p className="text-sm">
                    {stats.sessions} phiên · Thay đổi kỳ: {formatPct(stats.periodReturnPct)} ·
                    Sụt giảm tối đa: {stats.maxDrawdownPct.toFixed(2)}%
                  </p>
                ) : null}
              </>
            ) : (
              <p className="text-sm">Đang tải dữ liệu nến để dựng đường giá trị...</p>
            )}
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-sm">
                Mã
                <input
                  value={simSymbol}
                  onChange={(event) => setSimSymbol(event.target.value)}
                  placeholder="FPT"
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 uppercase dark:border-zinc-700"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Thao tác
                <select
                  value={simAction}
                  onChange={(event) => setSimAction(event.target.value as "buy" | "sell")}
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 dark:border-zinc-700"
                >
                  <option value="buy">Mua thêm</option>
                  <option value="sell">Bán bớt</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Số lượng
                <input
                  value={simQuantity}
                  onChange={(event) => setSimQuantity(event.target.value)}
                  inputMode="numeric"
                  placeholder="100"
                  className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 dark:border-zinc-700"
                />
              </label>
            </div>
            {simulation && "error" in simulation ? (
              <p className="text-sm">{simulation.error}</p>
            ) : simulation ? (
              <p className="text-sm">
                {simulation.code} tại {formatVnd(Math.round(simulation.price))}:{" "}
                {simulation.currentQty.toLocaleString("vi-VN")} →{" "}
                {simulation.nextQty.toLocaleString("vi-VN")} cổ phiếu, giá vốn TB mới{" "}
                {formatVnd(simulation.nextAvgCost)}, giá trị vị thế{" "}
                {formatVnd(Math.round(simulation.nextValue))} ({simulation.nextWeightPct.toFixed(1)}%
                danh mục), tổng giá trị danh mục {formatVnd(Math.round(simulation.nextTotalValue))}.
                Kết quả chỉ để tham khảo, không được lưu.
              </p>
            ) : null}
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
