"""VN30 and VN100 index futures: calendar, pricing, signals, sizing and backtest."""
import math
import random
from datetime import date, timedelta

import pytest

from app.futures import (
    VN30, VN100, CostModel, Dividend, ExpiryCalendar, FuturesBar, SizingRule, TermPoint, TrendParams,
    adjusted_closes, atr, basis, fair_value, implied_carry, realized_vol, run_backtest, size_position,
    term_structure, trend_signals,
)
from app.futures.signals import daily_returns

CAL = ExpiryCalendar()


# --- contracts and calendar --------------------------------------------------

def test_both_contracts_share_terms_and_differ_by_underlying():
    for spec in (VN30, VN100):
        assert spec.multiplier_vnd == 100_000 and spec.tick_points == 0.1 and spec.price_limit == 0.07
    assert (VN30.code_prefix, VN100.code_prefix) == ("41I1", "41I2")
    assert VN30.notional_vnd(1_350.0, 2) == 270_000_000
    assert VN100.round_to_tick(1_234.567) == pytest.approx(1_234.6)


def test_last_trading_day_is_the_third_thursday():
    assert CAL.last_trading_day(2026, 12) == date(2026, 12, 17)
    assert CAL.last_trading_day(2027, 1) == date(2027, 1, 21)
    assert CAL.last_trading_day(2026, 8) == date(2026, 8, 20)


def test_last_trading_day_moves_back_over_a_holiday():
    holiday = ExpiryCalendar(frozenset({date(2026, 12, 17)}))
    assert holiday.last_trading_day(2026, 12) == date(2026, 12, 16)


def test_listed_series_on_a_given_day():
    assert CAL.series(date(2026, 12, 7)) == {
        "F1M": date(2026, 12, 17), "F2M": date(2027, 1, 21),
        "F1Q": date(2027, 3, 18), "F2Q": date(2027, 6, 17),
    }
    # On expiry day the expiring contract is still the front month; the day after it is not.
    assert CAL.series(date(2026, 12, 17))["F1M"] == date(2026, 12, 17)
    assert CAL.series(date(2026, 12, 18))["F1M"] == date(2027, 1, 21)
    # When the next month is a quarter month, the quarterly series are the two after it.
    assert list(CAL.series(date(2026, 2, 2)).values()) == [
        date(2026, 2, 19), date(2026, 3, 19), date(2026, 6, 18), date(2026, 9, 17)]


def test_sessions_between_skips_weekends_and_holidays():
    assert CAL.sessions_between(date(2026, 12, 11), date(2026, 12, 18)) == 5
    assert CAL.sessions_between(date(2026, 4, 29), date(2026, 5, 4)) == 1  # 30/4 and 1/5 closed


# --- pricing -----------------------------------------------------------------

def test_fair_value_by_hand():
    # S=1,350, r=4%, 30 days, no dividend: 1,350 * e^(0.04*30/365)
    assert fair_value(1_350, 0.04, 30) == pytest.approx(1_350 * math.exp(0.04 * 30 / 365))
    with_div = fair_value(1_350, 0.04, 30, [Dividend(10, 5.0)])
    assert with_div == pytest.approx(1_350 * math.exp(0.04 * 30 / 365) - 5.0 * math.exp(0.04 * 20 / 365))
    # A dividend after expiry does not count.
    assert fair_value(1_350, 0.04, 30, [Dividend(40, 5.0)]) == fair_value(1_350, 0.04, 30)


def test_basis_and_band():
    b = basis(1_355.0, 1_350.0, 0.04, 30)
    assert b.basis_points == pytest.approx(5.0)
    assert b.annualized_basis == pytest.approx(5 / 1_350 * 365 / 30)
    assert b.mispricing_points == pytest.approx(1_355 - b.fair_value)
    assert not b.outside_band  # 0.5 point from fair value, band is 5.4 points
    assert basis(1_380.0, 1_350.0, 0.04, 30).outside_band
    assert basis(1_350.0, 1_350.0, 0.04, 0).annualized_basis is None


def test_implied_carry_inverts_fair_value():
    f = fair_value(1_350, 0.05, 60)
    assert implied_carry(f, 1_350, 60) == pytest.approx(0.05)
    assert implied_carry(f, 1_350, 0) is None


def test_term_structure_shape_and_roll_yield():
    pts = [TermPoint("F2M", 45, 1_356.0), TermPoint("F1M", 10, 1_352.0), TermPoint("F1Q", 100, 1_360.0)]
    ts = term_structure(pts, 1_350.0)
    assert ts.state == "CONTANGO" and ts.front_vs_spot == "PREMIUM"
    pair, points, roll = ts.calendar_spreads[0]
    assert pair == "F1M-F2M" and points == pytest.approx(4.0)
    assert roll == pytest.approx((1_352 / 1_356 - 1) * 365 / 35)
    assert term_structure([TermPoint("F1M", 10, 1_340), TermPoint("F2M", 40, 1_330)], 1_350).state == "BACKWARDATION"


# --- signals -----------------------------------------------------------------

def sessions(n, start=date(2025, 1, 2)):
    out, day = [], start
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day += timedelta(days=1)
    return out


def series(closes, *, roll_every=None, gap=0.0, start=date(2025, 1, 2)):
    """Bars from closes; every ``roll_every`` bars the contract changes and the
    new contract trades ``gap`` points away from the old one."""
    bars, offset, contract = [], 0.0, 0
    days = sessions(len(closes), start)
    prev = closes[0]
    for i, (day, c) in enumerate(zip(days, closes)):
        if roll_every and i and i % roll_every == 0:
            contract += 1
            offset += gap
        price = c + offset
        o = (prev + offset) if i else price
        bars.append(FuturesBar(day, f"C{contract}", o, max(o, price) + 1, min(o, price) - 1, price, 1_000))
        prev = c
    return bars


def test_roll_gap_does_not_create_a_return():
    flat = [1_300.0] * 40
    bars = series(flat, roll_every=20, gap=25.0)
    assert bars[20].contract != bars[19].contract and bars[20].close - bars[19].close == pytest.approx(25.0)
    assert all(abs(r) < 1e-12 for r in daily_returns(bars))
    adj = adjusted_closes(bars)
    assert adj[0] == pytest.approx(adj[-1])


def test_true_range_ignores_the_previous_contract():
    bars = series([1_300.0] * 30, roll_every=15, gap=40.0)
    assert atr(bars, 14) == pytest.approx(2.0)


def test_uptrend_goes_long_downtrend_goes_short():
    up = series([1_000 * 1.004 ** i for i in range(80)])
    down = series([1_000 * 0.996 ** i for i in range(80)])
    assert trend_signals(up)[-1].direction == 1
    assert trend_signals(down)[-1].direction == -1
    assert len(trend_signals(up)) == 80 - TrendParams().warmup + 1


def test_signals_never_use_later_bars():
    rng = random.Random(3)
    closes = [1_300.0]
    for _ in range(120):
        closes.append(closes[-1] * (1 + rng.gauss(0, 0.012)))
    bars = series(closes, roll_every=21, gap=8.0)
    full = {s.session: (s.direction, s.votes) for s in trend_signals(bars)}
    for cut in (60, 85, 110):
        partial = trend_signals(bars[:cut])
        assert (partial[-1].direction, partial[-1].votes) == full[bars[cut - 1].session]


def test_high_volatility_stands_aside():
    closes = [1_000.0]
    for i in range(79):
        closes.append(closes[-1] * (1.01 + (0.06 if i % 2 else -0.05)))
    s = trend_signals(series(closes), TrendParams(max_vol=0.45))[-1]
    assert s.direction == 0 and s.reason == "VOLATILITY_TOO_HIGH"
    assert realized_vol(series(closes)) > 0.45


# --- risk --------------------------------------------------------------------

def test_costs_by_hand():
    costs = CostModel()
    # 1 contract at 1,350: notional 135,000,000; margin 17% = 22,950,000; transfer value 11,475,000.
    assert costs.margin_vnd(VN30, 1_350) == pytest.approx(22_950_000)
    assert costs.transfer_value_vnd(VN30, 1_350) == pytest.approx(11_475_000)
    # fee 2,700 + tax 0.1% x 11,475,000 = 11,475 + slippage 1 tick = 10,000
    assert costs.side_cost_vnd(VN30, 1_350, 1) == pytest.approx(2_700 + 11_475 + 10_000)
    assert costs.side_cost_vnd(VN30, 1_350, -3) == pytest.approx(3 * (2_700 + 11_475 + 10_000))


def test_sizing_takes_the_tighter_budget():
    # Equity 1 billion, risk 1% = 10,000,000; stop 2 x 15 = 30 points = 3,000,000 per contract -> 3.
    s = size_position(1_000_000_000, 1_350, 15.0, VN30)
    assert (s.by_risk, s.contracts) == (3, 3)
    # Margin budget 50% of 100,000,000 / 22,950,000 = 2 contracts.
    small = size_position(100_000_000, 1_350, 1.0, VN30)
    assert small.by_margin == 2 and small.contracts == 2
    assert small.loss_pct_margin_per_1pct_move == pytest.approx(0.01 / 0.17)
    assert size_position(1e9, 1_350, 15.0, VN30, rule=SizingRule(max_contracts=1)).contracts == 1
    assert size_position(1e9, 1_350, 0.0, VN30).contracts == 0


# --- backtest ----------------------------------------------------------------

def no_costs():
    return CostModel(exchange_fee_vnd=0, position_fee_vnd=0, tax_rate=0, slippage_ticks=0)


def test_backtest_profits_from_a_clean_trend_and_accounts_costs():
    bars = series([1_000 + 2.0 * i for i in range(150)], roll_every=21, gap=6.0)
    free = run_backtest(bars, VN100, costs=no_costs())
    paid = run_backtest(bars, VN100)
    assert free.net_pnl_vnd > 0 and free.costs_vnd == 0
    assert paid.net_pnl_vnd == pytest.approx(paid.gross_pnl_vnd - paid.costs_vnd)
    assert paid.net_pnl_vnd < free.net_pnl_vnd
    # Each roll closes the position on the old contract's last bar and reopens on the new one.
    assert all(t.exit_session <= max(b.session for b in bars if b.contract == t.contract) for t in paid.trades)
    assert len({t.contract for t in paid.trades}) > 3


def test_backtest_trades_next_open_after_the_signal():
    bars = series([1_000 + 2.0 * i for i in range(80)])
    result = run_backtest(bars, VN30, costs=no_costs())
    first_signal = next(s for s in trend_signals(bars) if s.direction)
    entry = result.trades[0]
    idx = [b.session for b in bars].index(first_signal.session)
    assert entry.entry_session == bars[idx + 1].session and entry.entry_price == bars[idx + 1].open


def test_roll_gap_is_not_counted_as_profit():
    # Flat market with large upward gaps at each roll: no real move, so no gross profit.
    flat = [1_200.0 + (0.5 if i % 2 else -0.5) for i in range(150)]
    bars = series(flat, roll_every=21, gap=50.0)
    result = run_backtest(bars, VN30, costs=no_costs(), params=TrendParams(agreement=1 / 3, max_vol=None))
    assert len(result.trades) > 3  # positions were held across rolls
    one_gap_one_contract = 50.0 * VN30.multiplier_vnd
    assert abs(result.gross_pnl_vnd) < one_gap_one_contract


def test_backtest_reports_summary_statistics():
    rng = random.Random(7)
    closes = [1_300.0]
    for _ in range(300):
        closes.append(closes[-1] * (1 + 0.0005 + rng.gauss(0, 0.012)))
    result = run_backtest(series(closes, roll_every=21, gap=3.0), VN30)
    assert 0 <= result.max_drawdown_pct < 1
    assert 0 <= result.exposure <= 1
    assert result.sharpe is None or math.isfinite(result.sharpe)
    assert len(result.equity_curve) == result.sessions
    assert result.final_equity_vnd == pytest.approx(result.equity_curve[-1])


def test_cached_summary_single_flight_and_expiry():
    import threading
    from datetime import date as _d

    from app.futures.run import CachedSummary

    calls, now = [], [0.0]
    gate = threading.Event()

    def slow(underlying, start, end, *, holidays, capital_vnd):
        calls.append(holidays)
        gate.wait(1)
        return {"u": underlying}

    cache = CachedSummary(slow, holidays=frozenset({_d(2024, 4, 18)}), ttl_seconds=10, clock=lambda: now[0])
    args = ("VN30", _d(2024, 1, 1), _d(2024, 6, 1))
    threads = [threading.Thread(target=cache, args=args, kwargs={"capital_vnd": 1e9}) for _ in range(4)]
    for t in threads:
        t.start()
    gate.set()
    for t in threads:
        t.join()
    assert len(calls) == 1 and calls[0] == frozenset({_d(2024, 4, 18)})
    now[0] = 11
    cache(*args, capital_vnd=1e9)
    assert len(calls) == 2


def test_holiday_on_third_thursday_moves_last_trading_day():
    from datetime import date as _d

    from app.futures.contracts import ExpiryCalendar, parse_holidays

    cal = ExpiryCalendar(parse_holidays("2024-04-18, not-a-date"))
    assert cal.series(_d(2024, 4, 1))["F1M"] == _d(2024, 4, 17)
    assert ExpiryCalendar().series(_d(2024, 4, 1))["F1M"] == _d(2024, 4, 18)


def test_backtest_on_no_bars_does_not_crash():
    from app.futures.backtest import run_backtest
    from app.futures.contracts import VN30

    result = run_backtest([], VN30, capital_vnd=1e9)
    assert result.sessions == 0 and result.trades == ()
