"""Daily backtest of the trend signal on a front-month futures series.

Timing: the signal is read at the close of day t and traded at the open of day
t+1, so no decision sees a later price. A position is held at a fixed size
until the direction changes. On the last bar of a contract an open position is
closed at that close (the final settlement price is the 30-minute average of
the index; the close is used as its proxy) and the next contract is entered at
its first open if the signal still holds. Prices stay in memory; only the
summary leaves this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from math import sqrt
from statistics import fmean, pstdev

from .contracts import ContractSpec
from .risk import CostModel, SizingRule, size_position
from .signals import FuturesBar, TrendParams, atr, trend_signals, validate_series


@dataclass(frozen=True)
class Trade:
    contract: str
    direction: int
    contracts: int
    entry_session: date
    entry_price: float
    exit_session: date
    exit_price: float
    pnl_points: float  # per contract, before costs
    net_pnl_vnd: float  # after all costs of the trade


@dataclass(frozen=True)
class BacktestResult:
    sessions: int
    trades: tuple[Trade, ...]
    net_pnl_vnd: float
    gross_pnl_vnd: float
    costs_vnd: float
    final_equity_vnd: float
    win_rate: float | None
    max_drawdown_pct: float
    sharpe: float | None  # annualized from daily equity returns, None below 20 sessions
    exposure: float  # share of sessions ending with a position
    insufficient_trades: bool  # fewer than 10 closed trades: statistics are not meaningful
    equity_curve: tuple[float, ...] = field(repr=False, default=())


def run_backtest(
    bars: Sequence[FuturesBar],
    spec: ContractSpec,
    *,
    capital_vnd: float = 1_000_000_000.0,
    params: TrendParams = TrendParams(),
    costs: CostModel = CostModel(),
    rule: SizingRule = SizingRule(),
    atr_window: int = 14,
) -> BacktestResult:
    validate_series(bars)
    signals = {s.session: s.direction for s in trend_signals(bars, params)}
    mult = spec.multiplier_vnd

    equity = capital_vnd
    gross = total_costs = 0.0
    pos = 0  # signed contracts
    mark = 0.0
    open_trade: dict | None = None
    trades: list[Trade] = []
    curve: list[float] = []
    in_market = 0

    def close_position(session: date, price: float) -> None:
        nonlocal pos, equity, total_costs, open_trade
        cost = costs.side_cost_vnd(spec, price, pos)
        equity -= cost
        total_costs += cost
        t = open_trade
        t["costs"] += cost
        pts = (price - t["entry_price"]) * t["direction"]
        trades.append(Trade(
            t["contract"], t["direction"], t["contracts"], t["entry_session"], t["entry_price"],
            session, price, pts, pts * t["contracts"] * mult - t["costs"],
        ))
        pos, open_trade = 0, None

    for i, bar in enumerate(bars):
        if i > 0:
            prev = bars[i - 1]
            wanted = signals.get(prev.session, 0)
            direction = (pos > 0) - (pos < 0)
            if wanted != direction:
                if pos:
                    close_position(bar.session, bar.open)
                if wanted:
                    level = atr(bars[:i], atr_window)
                    n = size_position(equity, prev.close, level or 0.0, spec, costs, rule).contracts
                    if n:
                        cost = costs.side_cost_vnd(spec, bar.open, n)
                        equity -= cost
                        total_costs += cost
                        pos, mark = wanted * n, bar.open
                        open_trade = {
                            "contract": bar.contract, "direction": wanted, "contracts": n,
                            "entry_session": bar.session, "entry_price": bar.open, "costs": cost,
                        }
        if pos:
            move = pos * (bar.close - mark) * mult
            equity += move
            gross += move
            mark = bar.close
            last_of_contract = i + 1 == len(bars) or bars[i + 1].contract != bar.contract
            if last_of_contract:
                if i + 1 < len(bars):
                    close_position(bar.session, bar.close)
            else:
                fee = abs(pos) * costs.position_fee_vnd
                equity -= fee
                total_costs += fee
                open_trade["costs"] += fee
        in_market += pos != 0
        curve.append(equity)

    if pos:  # mark the open position out at the last close
        close_position(bars[-1].session, bars[-1].close)
        curve[-1] = equity

    returns = [b / a - 1 for a, b in zip(curve, curve[1:]) if a > 0]
    sharpe = None
    if len(returns) >= 20 and pstdev(returns) > 0:
        sharpe = fmean(returns) / pstdev(returns) * sqrt(250)
    peak, max_dd = capital_vnd, 0.0
    for value in curve:
        peak = max(peak, value)
        max_dd = max(max_dd, 1 - value / peak if peak > 0 else 0.0)
    wins = [t for t in trades if t.net_pnl_vnd > 0]
    return BacktestResult(
        sessions=len(bars),
        trades=tuple(trades),
        net_pnl_vnd=equity - capital_vnd,
        gross_pnl_vnd=gross,
        costs_vnd=total_costs,
        final_equity_vnd=equity,
        win_rate=len(wins) / len(trades) if trades else None,
        max_drawdown_pct=max_dd,
        sharpe=sharpe,
        exposure=in_market / len(bars) if bars else 0.0,
        insufficient_trades=len(trades) < 10,
        equity_curve=tuple(curve),
    )
