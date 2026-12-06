"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  PageHeading,
  Panel,
  redirectIfAuthError,
  LoginRequired,
  useRequireAuth,
} from "@/components/app-shell";
import {
  deletePortfolioPosition,
  errorMessage,
  getMarketCandles,
  getMarketLatest,
  getPortfolio,
  putPortfolio,
  type MarketCandle,
  type MarketQuote,
  type PortfolioPosition,
} from "@/lib/api";
import { formatDate, formatVnd } from "@/lib/format";
import { useT } from "@/lib/i18n";

// Provider quotes VN equity prices in thousand VND; portfolio cost basis is VND.
const PRICE_TO_VND = 1000;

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

function pnlClass(value: number | null): string {
  if (value === null || value === 0) return "";
  return value > 0 ? "text-[var(--positive)]" : "text-[var(--negative)]";
}

export default function PortfolioPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const [positions, setPositions] = useState<PortfolioPosition[] | null>(null);
  const [totalCostBasis, setTotalCostBasis] = useState(0);
  const [quotes, setQuotes] = useState<Record<string, MarketQuote>>({});
  const [quoteErrors, setQuoteErrors] = useState<string[]>([]);
  const [candlesBySymbol, setCandlesBySymbol] = useState<Record<string, MarketCandle[]>>({});
  const [marketLoadedKey, setMarketLoadedKey] = useState<string | null>(null);
  const marketKey = positions && positions.length > 0
    ? positions.map((position) => position.symbol).join(",")
    : null;
  const marketLoading = marketKey !== null && marketLoadedKey !== marketKey;
  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [avgCost, setAvgCost] = useState("");
  const [editingSymbol, setEditingSymbol] = useState<string | null>(null);
  const [simSymbol, setSimSymbol] = useState("");
  const [simAction, setSimAction] = useState<"buy" | "sell">("buy");
  const [simQuantity, setSimQuantity] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getPortfolio()
      .then((portfolioResponse) => {
        if (cancelled) return;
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
    const symbols = positions.map((position) => position.symbol);
    const key = symbols.join(",");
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
        if (!cancelled) setMarketLoadedKey(key);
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

  const loading = positions === null && !error;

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
    if (!quote) return { error: t(`Chưa có giá hiện tại cho mã ${code}.`, `No current price for ${code} yet.`) };
    const existing = positions.find((position) => position.symbol === code);
    const currentQty = existing?.quantity ?? 0;
    const currentCost = existing?.avg_cost_vnd ?? 0;
    if (simAction === "sell" && qty > currentQty) {
      return {
        error: t(
          `Chỉ đang nắm giữ ${currentQty.toLocaleString("vi-VN")} cổ phiếu ${code}.`,
          `You only hold ${currentQty.toLocaleString("en-US")} shares of ${code}.`,
        ),
      };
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
  }, [simSymbol, simQuantity, simAction, positions, quotes, totalCurrentValue, t]);

  function startEdit(position: PortfolioPosition) {
    setEditingSymbol(position.symbol);
    setSymbol(position.symbol);
    setQuantity(String(position.quantity));
    setAvgCost(String(position.avg_cost_vnd));
    setError(null);
  }

  function cancelEdit() {
    setEditingSymbol(null);
    setSymbol("");
    setQuantity("");
    setAvgCost("");
  }

  async function handleSavePosition(event: React.FormEvent) {
    event.preventDefault();
    if (positions === null) return;
    const qty = Number.parseInt(quantity, 10);
    const cost = Number.parseInt(avgCost || "0", 10);
    const code = symbol.trim().toUpperCase();
    if (!code || !Number.isFinite(qty) || qty <= 0 || !Number.isFinite(cost) || cost < 0) {
      setError(t("Nhập mã, số lượng dương và giá vốn trung bình hợp lệ.", "Enter a ticker, a positive quantity and a valid average cost."));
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
      cancelEdit();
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
      if (editingSymbol === code) cancelEdit();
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
      <AppShell title={t("Danh mục", "Portfolio")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell title={t("Danh mục", "Portfolio")}>
      <p className="eyebrow">QUANTIK / PORTFOLIO LAB</p>
      <PageHeading
        title="Portfolio Intelligence"
        description={t("Hiểu nguồn rủi ro. Kiểm chứng kịch bản. Chủ động với danh mục.", "Understand your risk sources. Test scenarios. Stay ahead of your portfolio.")}
      />
      <div className="flex flex-col gap-6">
        {error ? <ErrorNotice message={error} /> : null}
        {loading ? <p>{t("Đang tải...", "Loading...")}</p> : null}

        {positions !== null && positions.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-3">
            <section className="panel p-5">
              <p className="text-sm text-[var(--muted)]">{t("Tổng vốn đã bỏ", "Total invested")}</p>
              <p className="mt-1 text-2xl font-semibold">{formatVnd(totalCostBasis)}</p>
            </section>
            <section className="panel p-5">
              <p className="text-sm text-[var(--muted)]">{t("Giá trị hiện tại", "Current value")}</p>
              <p className="mt-1 text-2xl font-semibold">
                {hasQuotes ? formatVnd(Math.round(totalCurrentValue)) : "-"}
              </p>
            </section>
            <section className="panel p-5">
              <p className="text-sm text-[var(--muted)]">{t("Lãi/lỗ chưa thực hiện", "Unrealized P/L")}</p>
              <p className={`mt-1 text-2xl font-semibold ${pnlClass(hasQuotes ? totalPnl : null)}`}>
                {hasQuotes
                  ? `${formatVnd(Math.round(totalPnl))} (${formatPct(totalPnlPct)})`
                  : "-"}
              </p>
            </section>
          </div>
        ) : null}

        {positions !== null ? (
          <Panel title={t("Vị thế nắm giữ", "Positions")}>
            <div className="flex flex-col gap-4 p-5">
              {positions.length === 0 ? (
                <p>{t("Chưa có vị thế nào. Thêm mã bạn đang nắm giữ ở biểu mẫu bên dưới.", "No positions yet. Add the tickers you hold using the form below.")}</p>
              ) : (
                <>
                  {marketLoading ? <p className="text-sm">{t("Đang lấy giá thị trường...", "Fetching market prices...")}</p> : null}
                  {quoteErrors.length > 0 ? (
                    <p className="text-sm">{t("Chưa lấy được giá cho", "Could not get prices for")}: {quoteErrors.join(", ")}.</p>
                  ) : null}
                  <div className="overflow-x-auto">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>{t("Mã", "Ticker")}</th>
                          <th>{t("Số lượng", "Quantity")}</th>
                          <th>{t("Giá vốn TB", "Avg cost")}</th>
                          <th>{t("Giá hiện tại", "Current price")}</th>
                          <th>{t("Giá trị hiện tại", "Current value")}</th>
                          <th>{t("Lãi/lỗ", "P/L")}</th>
                          <th>{t("Tỷ trọng", "Weight")}</th>
                          <th>{t("Ghi chú", "Notes")}</th>
                          <th></th>
                        </tr>
                      </thead>
                      <tbody>
                        {valued.map(({ position, quote, currentValue, pnl, pnlPct }) => (
                          <tr key={position.id}>
                            <td className="font-medium">
                              <Link
                                href={`/analysis?symbol=${position.symbol}`}
                                className="text-link"
                              >
                                {position.symbol}
                              </Link>
                            </td>
                            <td>{position.quantity.toLocaleString("vi-VN")}</td>
                            <td>{formatVnd(position.avg_cost_vnd)}</td>
                            <td>
                              {quote ? (
                                <>
                                  {formatVnd(Math.round(quote.close * PRICE_TO_VND))}
                                  <span className={`block text-xs ${pnlClass(quote.change_pct)}`}>
                                    {formatPct(quote.change_pct)} ({formatDate(quote.date)})
                                  </span>
                                </>
                              ) : (
                                "-"
                              )}
                            </td>
                            <td>
                              {currentValue !== null ? formatVnd(Math.round(currentValue)) : "-"}
                            </td>
                            <td className={pnlClass(pnl)}>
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
                            <td>
                              {currentValue !== null && totalCurrentValue > 0
                                ? `${((currentValue / totalCurrentValue) * 100).toFixed(1)}%`
                                : "-"}
                            </td>
                            <td>{position.note ?? "-"}</td>
                            <td>
                              <div className="flex gap-3">
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => startEdit(position)}
                                  className="text-link disabled:opacity-50"
                                >
                                  {t("Sửa", "Edit")}
                                </button>
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => handleRemovePosition(position.symbol)}
                                  className="text-link disabled:opacity-50"
                                >
                                  {t("Xoá", "Delete")}
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              <form onSubmit={handleSavePosition} className="flex flex-wrap items-end gap-3">
                <label className="field">
                  {t("Mã cổ phiếu", "Ticker")}
                  <input
                    value={symbol}
                    onChange={(event) => setSymbol(event.target.value)}
                    placeholder="FPT"
                    disabled={editingSymbol !== null}
                    className="uppercase"
                  />
                </label>
                <label className="field">
                  {t("Số lượng", "Quantity")}
                  <input
                    value={quantity}
                    onChange={(event) => setQuantity(event.target.value)}
                    inputMode="numeric"
                    placeholder="100"
                  />
                </label>
                <label className="field">
                  {t("Giá vốn trung bình (VND)", "Average cost (VND)")}
                  <input
                    value={avgCost}
                    onChange={(event) => setAvgCost(event.target.value)}
                    inputMode="numeric"
                    placeholder="120000"
                  />
                </label>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? t("Đang lưu...", "Saving...") : editingSymbol ? t("Lưu vị thế", "Save position") : t("Thêm vị thế", "Add position")}
                </button>
                {editingSymbol ? (
                  <button
                    type="button"
                    onClick={cancelEdit}
                    className="btn-secondary"
                  >
                    {t("Huỷ sửa", "Cancel edit")}
                  </button>
                ) : null}
              </form>
            </div>
          </Panel>
        ) : null}

        {positions !== null && positions.length > 0 ? (
          <Panel title={t("Mô phỏng danh mục", "Portfolio simulation")}>
            <div className="flex flex-col gap-4 p-5">
              {chart ? (
                <>
                  <svg
                    viewBox={`0 0 ${chart.width} ${chart.height}`}
                    className="w-full max-w-2xl text-[var(--positive)]"
                    role="img"
                    aria-label={t("Đường giá trị danh mục theo phiên", "Portfolio value by session")}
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
                      {stats.sessions} {t("phiên", "sessions")} · {t("Thay đổi kỳ", "Period change")}:{" "}
                      {formatPct(stats.periodReturnPct)} · {t("Sụt giảm tối đa", "Max drawdown")}:{" "}
                      {stats.maxDrawdownPct.toFixed(2)}%
                    </p>
                  ) : null}
                </>
              ) : (
                <p className="text-sm">{t("Đang tải dữ liệu nến để dựng đường giá trị...", "Loading candles to build the value curve...")}</p>
              )}
              <div className="flex flex-wrap items-end gap-3">
                <label className="field">
                  {t("Mã", "Ticker")}
                  <input
                    value={simSymbol}
                    onChange={(event) => setSimSymbol(event.target.value)}
                    placeholder="FPT"
                    className="uppercase"
                  />
                </label>
                <label className="field">
                  {t("Thao tác", "Action")}
                  <select
                    value={simAction}
                    onChange={(event) => setSimAction(event.target.value as "buy" | "sell")}
                  >
                    <option value="buy">{t("Mua thêm", "Buy more")}</option>
                    <option value="sell">{t("Bán bớt", "Sell some")}</option>
                  </select>
                </label>
                <label className="field">
                  {t("Số lượng", "Quantity")}
                  <input
                    value={simQuantity}
                    onChange={(event) => setSimQuantity(event.target.value)}
                    inputMode="numeric"
                    placeholder="100"
                  />
                </label>
              </div>
              {simulation && "error" in simulation ? (
                <p className="text-sm">{simulation.error}</p>
              ) : simulation ? (
                <p className="text-sm">
                  {simulation.code} {t("tại", "at")} {formatVnd(Math.round(simulation.price))}:{" "}
                  {simulation.currentQty.toLocaleString("vi-VN")} →{" "}
                  {simulation.nextQty.toLocaleString("vi-VN")} {t("cổ phiếu, giá vốn TB mới", "shares, new avg cost")}{" "}
                  {formatVnd(simulation.nextAvgCost)}, {t("giá trị vị thế", "position value")}{" "}
                  {formatVnd(Math.round(simulation.nextValue))} ({simulation.nextWeightPct.toFixed(1)}%{" "}
                  {t("danh mục", "of portfolio")}), {t("tổng giá trị danh mục", "total portfolio value")}{" "}
                  {formatVnd(Math.round(simulation.nextTotalValue))}.{" "}
                  {t("Kết quả chỉ để tham khảo, không được lưu.", "For reference only; not saved.")}
                </p>
              ) : null}
            </div>
          </Panel>
        ) : null}
      </div>
    </AppShell>
  );
}
