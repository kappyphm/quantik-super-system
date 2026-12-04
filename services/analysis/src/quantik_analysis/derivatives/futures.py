"""Hop dong tuong lai chi so: cost-of-carry, basis, implied carry, spread lich, P&L, ky quy, phi."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from scipy.optimize import brentq

from .calendar import TradingCalendar, year_fraction
from .curves import DividendSchedule, RateCurve
from .rules import (
    VN30F,
    ArbitrageCosts,
    FuturesSpec,
    SettlementMethod,
    ceil_to_tick,
    floor_to_tick,
)

Dividends = Sequence[tuple[float, float]]  # [(t_i nam, diem_i)]


def pv_dividends(dividends: Dividends, rate: float, t: float) -> float:
    """PV cac co tuc (t_i, diem) voi 0 < t_i <= t, chiet khau lai suat phang ``rate``."""
    return sum(amt * math.exp(-rate * ti) for ti, amt in dividends if 0 < ti <= t)


def theoretical_futures(
    spot: float,
    t: float,
    rate: float,
    dividends: Dividends = (),
    pv_div: float | None = None,
) -> float:
    """F = (S - PV(div)) e^{rT}. ``pv_div`` (neu cho) thay cho ``dividends``."""
    if spot <= 0:
        raise ValueError("spot phai duong")
    if t < 0:
        raise ValueError("t phai khong am")
    pv = pv_dividends(dividends, rate, t) if pv_div is None else pv_div
    if pv >= spot:
        raise ValueError("PV co tuc >= spot")
    return (spot - pv) * math.exp(rate * t)


def theoretical_futures_from_curve(
    spot: float,
    asof: date,
    expiry: date,
    curve: RateCurve,
    schedule: DividendSchedule | None = None,
    basis: int = 365,
) -> float:
    """Cost-of-carry voi duong lai suat va lich co tuc co ngay."""
    t = year_fraction(asof, expiry, basis)
    pv = schedule.present_value(asof, expiry, curve, basis) if schedule else 0.0
    return (spot - pv) / curve.discount(t)


def basis(futures: float, spot: float) -> float:
    """Basis thuc te = F - S (diem)."""
    return futures - spot


def theoretical_basis(
    spot: float, t: float, rate: float, dividends: Dividends = ()
) -> float:
    return theoretical_futures(spot, t, rate, dividends) - spot


def basis_mispricing(
    futures: float, spot: float, t: float, rate: float, dividends: Dividends = ()
) -> float:
    """Basis thuc te tru basis ly thuyet = F_thi_truong - F_ly_thuyet (diem). > 0: tuong lai dat."""
    return futures - theoretical_futures(spot, t, rate, dividends)


def implied_carry(
    futures: float,
    spot: float,
    t: float,
    dividends: Dividends = (),
    bounds: tuple[float, float] = (-1.0, 2.0),
) -> float:
    """Lai suat carry lien tuc r sao cho F = (S - PV_r(div)) e^{rT} (Brent)."""
    if t <= 0:
        raise ValueError("t phai duong")
    if futures <= 0 or spot <= 0:
        raise ValueError("gia phai duong")
    live = [(ti, a) for ti, a in dividends if 0 < ti <= t]
    if not live:
        return math.log(futures / spot) / t

    def f(r: float) -> float:
        return (spot - pv_dividends(live, r, t)) * math.exp(r * t) - futures

    lo, hi = bounds
    if f(lo) * f(hi) > 0:
        raise ValueError("khong tim duoc implied carry trong khoang cho phep")
    return float(brentq(f, lo, hi, xtol=1e-14, rtol=1e-13))


def implied_dividend(
    futures: float, spot: float, t: float, rate: float
) -> tuple[float, float]:
    """Co tuc ngam dinh: (PV, gia tri tuong lai tai T) tinh bang diem.

    PV = S - F e^{-rT}; FV = S e^{rT} - F.
    """
    pv = spot - futures * math.exp(-rate * t)
    return pv, pv * math.exp(rate * t)


def calendar_spread_fair(
    spot: float, t_near: float, t_far: float, rate: float, dividends: Dividends = ()
) -> float:
    """Gia tri ly thuyet spread lich F_far - F_near (diem)."""
    if t_far <= t_near:
        raise ValueError("can t_far > t_near")
    return theoretical_futures(spot, t_far, rate, dividends) - theoretical_futures(
        spot, t_near, rate, dividends
    )


def calendar_spread_mispricing(
    f_near: float,
    f_far: float,
    spot: float,
    t_near: float,
    t_far: float,
    rate: float,
    dividends: Dividends = (),
) -> float:
    """Spread thi truong tru spread ly thuyet (diem)."""
    return (f_far - f_near) - calendar_spread_fair(spot, t_near, t_far, rate, dividends)


# --- cuon hop dong ------------------------------------------------------
@dataclass(frozen=True)
class RollEvent:
    expiry: date
    roll_date: date


def roll_schedule(
    start: date, end: date, calendar: TradingCalendar, spec: FuturesSpec = VN30F
) -> list[RollEvent]:
    """Cac ky dao han trong [start, end] va phien cuon (sau dao han ``spec.roll_after...`` phien)."""
    return [
        RollEvent(e, calendar.roll_date(e, spec.roll_after_expiry_trading_days))
        for e in calendar.expiries_between(start, end)
    ]


def front_expiry(
    asof: date, calendar: TradingCalendar, spec: FuturesSpec = VN30F
) -> date:
    """Hop dong gan nhat dang giao dich tai ``asof`` (sau dao han tu dong sang ky ke tiep)."""
    e = calendar.next_expiry(asof)
    if asof > e:  # pragma: no cover - next_expiry da dam bao e >= asof
        e = calendar.next_expiry(asof, 1)
    return e


# --- P&L, ky quy, phi ------------------------------------------------
def pnl_points(entry: float, exit_: float, qty: float = 1.0) -> float:
    """P&L theo diem; qty co dau (+ mua, - ban)."""
    return (exit_ - entry) * qty


def pnl_vnd(
    entry: float, exit_: float, qty: float = 1.0, spec: FuturesSpec = VN30F
) -> float:
    return pnl_points(entry, exit_, qty) * spec.multiplier


def initial_margin(price: float, qty: float = 1.0, spec: FuturesSpec = VN30F) -> float:
    """Ky quy ban dau VND = |qty| * gia * he so nhan * ty le ky quy."""
    return abs(qty) * price * spec.multiplier * spec.initial_margin_rate


def calendar_nights(entry: date, exit_: date) -> int:
    return (exit_ - entry).days


def overnight_fee_vnd(
    nights: int, qty: float = 1.0, spec: FuturesSpec = VN30F
) -> float:
    """Phi VSDC theo dem (dem lich) giu vi the."""
    if nights < 0:
        raise ValueError("nights khong am")
    return abs(qty) * nights * spec.vsdc_fee_per_night_vnd


def round_trip_cost_points(spec: FuturesSpec = VN30F) -> float:
    """Phi + truot gia hai chieu, diem/hop dong (khong gom phi qua dem)."""
    return 2.0 * spec.cost_points_per_side


def net_pnl_vnd(
    entry: float,
    exit_: float,
    qty: float = 1.0,
    nights: int = 0,
    spec: FuturesSpec = VN30F,
    include_slippage: bool = True,
) -> float:
    """P&L rong VND: gop - phi 2 chieu - truot gia - VSDC qua dem."""
    gross = pnl_vnd(entry, exit_, qty, spec)
    fees = 2.0 * abs(qty) * spec.fee_per_side_vnd
    slip = (
        2.0 * abs(qty) * spec.slippage_ticks * spec.tick * spec.multiplier
        if include_slippage
        else 0.0
    )
    return gross - fees - slip - overnight_fee_vnd(nights, qty, spec)


def roll_cost_points(spec: FuturesSpec = VN30F) -> float:
    """Cuon hop dong = dong ky cu + mo ky moi: 2 chieu cost (diem)."""
    return 2.0 * spec.cost_points_per_side


def price_limits(reference: float, spec: FuturesSpec = VN30F) -> tuple[float, float]:
    """(tran, san) theo bien do cua spec, lam tron vao trong theo tick."""
    return (
        floor_to_tick(reference * (1.0 + spec.price_limit_pct), spec.tick),
        ceil_to_tick(reference * (1.0 - spec.price_limit_pct), spec.tick),
    )


def within_limits(price: float, reference: float, spec: FuturesSpec = VN30F) -> bool:
    ceiling, floor = price_limits(reference, spec)
    return floor - 1e-9 <= price <= ceiling + 1e-9


def final_settlement_price(
    last_window_prices: Sequence[float],
    official_close: float | None = None,
    spec: FuturesSpec = VN30F,
) -> float:
    """Gia thanh toan cuoi cung: CLOSE = gia dong cua; AVG_LAST_30M = trung binh cac gia cua so cuoi."""
    if spec.settlement is SettlementMethod.CLOSE:
        if official_close is None:
            if not last_window_prices:
                raise ValueError("can official_close hoac gia cuoi phien")
            return last_window_prices[-1]
        return official_close
    if not last_window_prices:
        raise ValueError("can last_window_prices cho AVG_LAST_30M")
    return sum(last_window_prices) / len(last_window_prices)


# --- bien gia tri hop ly khong arbitrage -------------------------------
@dataclass(frozen=True)
class FairValueBand:
    lower: float  # can duoi: duoi day, mua tuong lai - ban ro (reverse cash-and-carry) co lai
    upper: float  # can tren: tren day, ban tuong lai - mua ro (cash-and-carry) co lai
    carry_fair: float  # cost-of-carry khong chi phi voi lai suat trung binh vay/gui

    @property
    def width(self) -> float:
        return self.upper - self.lower


def fair_value_band(
    spot: float,
    t: float,
    dividends: Dividends = (),
    costs: ArbitrageCosts | None = None,
    spec: FuturesSpec = VN30F,
    borrow_rate: float | None = None,
    deposit_rate: float | None = None,
) -> FairValueBand:
    """Bien khong arbitrage cua gia tuong lai gom phi, thue, truot gia, chenh lai vay/gui.

    Can tren (mua ro vay lai ``borrow_rate``, ban tuong lai, thanh ly ro luc dao han):
        F_up = [S (1 + c_buy) e^{r_b T} - FV_div + C_fut] / (1 - c_sell)
    Can duoi (ban khong ro gui lai ``deposit_rate``, mua tuong lai, mua lai ro):
        F_lo = [S (1 - c_sell) e^{(r_d - borrow_fee) T} - FV_div - C_fut] / (1 + c_buy)
    FV_div: co tuc nhan lai gui tai ngay dao han; C_fut: phi + truot gia tuong lai 2 chieu (diem).
    Moi tham so chi phi la cau hinh unverified (``ArbitrageCosts``).
    """
    if spot <= 0 or t < 0:
        raise ValueError("spot > 0 va t >= 0")
    c = costs or ArbitrageCosts()
    rb = c.borrow_rate if borrow_rate is None else borrow_rate
    rd = c.deposit_rate if deposit_rate is None else deposit_rate
    live = [(ti, a) for ti, a in dividends if 0 < ti <= t]
    fv_div = sum(a * math.exp(rd * (t - ti)) for ti, a in live)
    c_fut = round_trip_cost_points(spec)
    upper = (spot * (1 + c.buy_cost_rate) * math.exp(rb * t) - fv_div + c_fut) / (
        1 - c.sell_cost_rate
    )
    lower = (
        spot * (1 - c.sell_cost_rate) * math.exp((rd - c.stock_borrow_fee_rate) * t)
        - fv_div
        - c_fut
    ) / (1 + c.buy_cost_rate)
    fair = theoretical_futures(spot, t, 0.5 * (rb + rd), dividends)
    return FairValueBand(lower, upper, fair)


@dataclass(frozen=True)
class BandCheck:
    flag: str  # "above" | "below" | "inside"
    excess_points: float  # >0 vuot can tren, <0 duoi can duoi, 0 neu trong band
    band: FairValueBand


def basis_band_check(
    futures: float,
    spot: float,
    t: float,
    dividends: Dividends = (),
    costs: ArbitrageCosts | None = None,
    spec: FuturesSpec = VN30F,
    borrow_rate: float | None = None,
    deposit_rate: float | None = None,
) -> BandCheck:
    """Co basis ngoai band: ``above`` (tuong lai qua dat), ``below`` (qua re), ``inside``."""
    band = fair_value_band(spot, t, dividends, costs, spec, borrow_rate, deposit_rate)
    if futures > band.upper:
        return BandCheck("above", futures - band.upper, band)
    if futures < band.lower:
        return BandCheck("below", futures - band.lower, band)
    return BandCheck("inside", 0.0, band)
