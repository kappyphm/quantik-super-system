"""Dinh gia chung quyen co bao dam (CW) thanh toan tien mat theo trung binh gia dong cua CKCS.

Gia thanh toan = trung binh gia dong cua CKCS ``n`` phien lien truoc ngay dao han (mac dinh 5).
Cac fixing da biet duoc xu ly chinh xac; fixing tuong lai mo phong GBM rui ro trung tinh.
Moi gia tri tra ve la gia MOT CW (da chia ty le chuyen doi n:1).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol

import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr

from .calendar import TradingCalendar, year_fraction
from .rules import CW_SPEC, WarrantSpec, cw_price_limits
from .vanilla import PriceBoundsError

__all__ = [
    "BreakEven",
    "FixingSet",
    "MCResult",
    "Richness",
    "VolSource",
    "Warrant",
    "WarrantGreeks",
    "adjust_for_dividend",
    "breakeven",
    "cw_price_limits",
    "fixing_set",
    "geometric_asian_price",
    "implied_vol_warrant",
    "itm_probability",
    "mc_price",
    "mm_price",
    "richness",
    "warrant_greeks",
]


@dataclass(frozen=True)
class Warrant:
    strike: float
    ratio: float  # n:1 -- n CW doi 1 co phieu
    is_call: bool = True

    def __post_init__(self) -> None:
        if self.strike <= 0 or self.ratio <= 0:
            raise ValueError("strike va ratio phai duong")


@dataclass(frozen=True)
class FixingSet:
    """``future_times`` (nam, tu hom nay) cua cac fixing chua biet; ``known_closes`` da biet."""

    future_times: tuple[float, ...]
    known_closes: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if any(t < 0 for t in self.future_times):
            raise ValueError("thoi gian fixing khong am")
        if any(c <= 0 for c in self.known_closes):
            raise ValueError("gia dong cua da biet phai duong")
        if len(self.future_times) + len(self.known_closes) == 0:
            raise ValueError("can it nhat 1 fixing")

    @property
    def n(self) -> int:
        return len(self.future_times) + len(self.known_closes)

    @property
    def known_sum(self) -> float:
        return float(sum(self.known_closes))

    def shifted(self, dt: float) -> FixingSet:
        """Lui thoi gian dt nam; fixing den han tro thanh t=0 (tai spot hien tai)."""
        return replace(
            self, future_times=tuple(max(t - dt, 0.0) for t in self.future_times)
        )


def fixing_set(
    asof: date,
    expiry: date,
    calendar: TradingCalendar,
    known_closes: Mapping[date, float] | None = None,
    spec: WarrantSpec = CW_SPEC,
) -> FixingSet:
    """Xac dinh cac phien fixing (``spec.settlement_days`` phien truoc dao han) tu lich.

    Phien <= asof can co gia dong trong ``known_closes`` (phien = asof chua co gia -> t=0).
    """
    known_closes = known_closes or {}
    dates = []
    cur = expiry
    for _ in range(spec.settlement_days):
        cur = calendar.prev_trading_day(cur)
        dates.append(cur)
    dates.sort()
    future, known = [], []
    for d in dates:
        if d in known_closes:
            known.append(float(known_closes[d]))
        elif d < asof:
            raise ValueError(f"thieu gia dong cua phien da qua {d}")
        else:
            future.append(max(year_fraction(asof, d, calendar.rules.year_basis), 0.0))
    return FixingSet(tuple(future), tuple(known))


def _validate(spot: float, vol: float, t_expiry: float, fix: FixingSet) -> None:
    if spot <= 0:
        raise ValueError("spot phai duong")
    if vol < 0:
        raise ValueError("vol phai khong am")
    if fix.future_times and t_expiry < max(fix.future_times) - 1e-12:
        raise ValueError("t_expiry phai >= fixing cuoi")
    if t_expiry < 0:
        raise ValueError("t_expiry phai khong am")


def _black_total(
    forward: float, strike: float, sv: float, df: float, is_call: bool
) -> float:
    sign = 1.0 if is_call else -1.0
    if sv < 1e-12:
        return df * max(sign * (forward - strike), 0.0)
    d1 = math.log(forward / strike) / sv + 0.5 * sv
    return (
        df
        * sign
        * (forward * float(ndtr(sign * d1)) - strike * float(ndtr(sign * (d1 - sv))))
    )


Dividends = Sequence[tuple[float, float]]  # [(t_i nam, co tuc tien mat / co phieu)]


class VolSource(Protocol):
    """Nguon vol thay cho so (vd. ``VolSurface``): implied_vol(strike, t, forward)."""

    def implied_vol(self, strike: float, t: float, forward: float) -> float: ...


def _escrow(
    dividends: Dividends, rate: float, t_expiry: float, times: np.ndarray
) -> tuple[float, np.ndarray]:
    """Escrowed dividend: (PV co tuc den dao han, gia tri tai moi fixing cua co tuc con lai)."""
    live = [(d, a) for d, a in dividends if 0 < d <= t_expiry]
    pv = sum(a * math.exp(-rate * d) for d, a in live)
    esc = np.array(
        [sum(a * math.exp(-rate * (d - t)) for d, a in live if d > t) for t in times],
        dtype=float,
    )
    return pv, esc


def _model(
    w: Warrant,
    spot: float,
    vol: float | VolSource,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    dividends: Dividends,
) -> tuple[float, float, np.ndarray]:
    """Giai vol (so hoac mat cong) va tach spot = X0 (phan ngau nhien) + co tuc escrow."""
    pv, esc = _escrow(dividends, rate, t_expiry, np.asarray(fix.future_times, float))
    x0 = spot - pv
    if spot > 0 and x0 <= 0:
        raise ValueError("PV co tuc >= spot")
    if not isinstance(vol, (int, float)):
        if t_expiry <= 0:
            vol = 0.0
        else:
            fwd = x0 * math.exp((rate - div_yield) * t_expiry)
            vol = float(vol.implied_vol(w.strike, t_expiry, fwd))
    _validate(spot, vol, t_expiry, fix)
    return float(vol), x0, esc


def mm_price(
    w: Warrant,
    spot: float,
    vol: float | VolSource,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    dividends: Dividends = (),
) -> float:
    """Moment matching (Levy / Turnbull-Wakeman) cho trung binh fixing, gia 1 CW.

    Co tuc roi rac theo escrowed dividend: S_t = X_t + PV_t(co tuc chua tra den dao han), X_t GBM.
    Phan ngau nhien khop lognormal (2 moment), phan escrow va fixing da biet tru vao strike
    (shifted lognormal). ``vol`` co the la mat cong (``VolSource``) tai (strike, T).
    """
    vol, x0, esc = _model(w, spot, vol, rate, div_yield, t_expiry, fix, dividends)
    n = fix.n
    df = math.exp(-rate * t_expiry)
    kstar = w.strike - (fix.known_sum + float(esc.sum())) / n
    times = np.asarray(fix.future_times, dtype=float)
    if times.size == 0:
        a = fix.known_sum / n
        sign = 1.0 if w.is_call else -1.0
        return df * max(sign * (a - w.strike), 0.0) / w.ratio
    m1, var = _x_moments(x0, vol, rate, div_yield, times, n)
    if kstar <= 0:  # chac chan trong tien (call) hoac vo gia tri (put)
        return df * (max(m1 - kstar, 0.0) if w.is_call else 0.0) / w.ratio
    sv = math.sqrt(math.log1p(var / (m1 * m1)))
    return _black_total(m1, kstar, sv, df, w.is_call) / w.ratio


def _x_moments(
    x0: float, vol: float, rate: float, div_yield: float, times: np.ndarray, n: int
) -> tuple[float, float]:
    """Ky vong va phuong sai cua (1/n) sum X_ti."""
    fwd = x0 * np.exp((rate - div_yield) * times) / n
    cov = np.expm1(vol**2 * np.minimum.outer(times, times))
    return float(fwd.sum()), float(fwd @ cov @ fwd)


def itm_probability(
    w: Warrant,
    spot: float,
    vol: float | VolSource,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    dividends: Dividends = (),
) -> float:
    """Xac suat rui ro trung tinh gia thanh toan (trung binh) o trong tien luc dao han (khop lognormal)."""
    vol, x0, esc = _model(w, spot, vol, rate, div_yield, t_expiry, fix, dividends)
    n = fix.n
    kstar = w.strike - (fix.known_sum + float(esc.sum())) / n
    times = np.asarray(fix.future_times, dtype=float)
    if times.size == 0:
        return float((fix.known_sum / n > w.strike) == w.is_call)
    m1, var = _x_moments(x0, vol, rate, div_yield, times, n)
    if kstar <= 0:
        return 1.0 if w.is_call else 0.0
    s2 = math.log1p(var / (m1 * m1))
    if s2 < 1e-24:
        p_call = 1.0 if m1 > kstar else 0.0
    else:
        s = math.sqrt(s2)
        p_call = float(ndtr((math.log(m1 / kstar) - 0.5 * s2) / s))
    return p_call if w.is_call else 1.0 - p_call


def geometric_asian_price(
    w: Warrant,
    spot: float,
    vol: float,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
) -> float:
    """Gia dong (closed form) cua quyen chon trung binh HINH HOC cung fixing (1 CW); la control variate."""
    _validate(spot, vol, t_expiry, fix)
    n = fix.n
    df = math.exp(-rate * t_expiry)
    c = float(np.sum(np.log(fix.known_closes))) / n if fix.known_closes else 0.0
    times = np.asarray(fix.future_times, dtype=float)
    sign = 1.0 if w.is_call else -1.0
    if times.size == 0:
        return df * max(sign * (math.exp(c) - w.strike), 0.0) / w.ratio
    drift = rate - div_yield - 0.5 * vol**2
    mu = c + float((math.log(spot) + drift * times).sum()) / n
    var = vol**2 * float(np.minimum.outer(times, times).sum()) / n**2
    s = math.sqrt(var)
    mean_g = math.exp(mu + 0.5 * var)
    if s < 1e-12:
        return df * max(sign * (math.exp(mu) - w.strike), 0.0) / w.ratio
    d1 = (mu - math.log(w.strike) + var) / s
    d2 = d1 - s
    return (
        df
        * sign
        * (mean_g * float(ndtr(sign * d1)) - w.strike * float(ndtr(sign * d2)))
        / w.ratio
    )


@dataclass(frozen=True)
class MCResult:
    price: float
    stderr: float
    n_paths: int
    beta: float = 0.0


def _simulate_payoffs(
    w: Warrant,
    spot: float,
    vol: float,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    z: np.ndarray,
    esc_sum: np.ndarray | float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Payoff (da chiet khau, chia ratio) so hoc va hinh hoc cho ma tran chuan z (n, m)."""
    times = np.asarray(sorted(fix.future_times), dtype=float)
    dt = np.diff(times, prepend=0.0)
    steps = (rate - div_yield - 0.5 * vol**2) * dt + vol * np.sqrt(dt) * z
    logs = math.log(spot) + np.cumsum(steps, axis=1)
    n = fix.n
    sign = 1.0 if w.is_call else -1.0
    disc = math.exp(-rate * t_expiry) / w.ratio
    arith = (fix.known_sum + np.exp(logs).sum(axis=1) + esc_sum) / n
    c = float(np.sum(np.log(fix.known_closes))) if fix.known_closes else 0.0
    geo = np.exp((c + logs.sum(axis=1)) / n)
    return (
        disc * np.maximum(sign * (arith - w.strike), 0.0),
        disc * np.maximum(sign * (geo - w.strike), 0.0),
    )


def mc_price(
    w: Warrant,
    spot: float,
    vol: float | VolSource,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    n_paths: int = 20_000,
    seed: int | None = 0,
    antithetic: bool = True,
    control_variate: bool = True,
    z: np.ndarray | None = None,
    dividends: Dividends = (),
) -> MCResult:
    """Monte Carlo GBM rui ro trung tinh, antithetic + control variate hinh hoc (1 CW).

    ``z`` (n_base, m) cho phep dung chung so ngau nhien (common random numbers) giua cac lan dinh gia.
    Sai so chuan tinh tren cac "don vi" doc lap (cap doi ung neu antithetic).
    Co tuc roi rac: escrowed dividend (X_t GBM + co tuc chua tra); control variate la trung binh
    hinh hoc cua X (closed form) nen van tuong quan cao.
    """
    vol, x0, esc = _model(w, spot, vol, rate, div_yield, t_expiry, fix, dividends)
    m = len(fix.future_times)
    if m == 0:
        return MCResult(
            mm_price(w, spot, vol, rate, div_yield, t_expiry, fix, dividends),
            0.0,
            0,
            0.0,
        )
    esc_sum = float(esc.sum())
    if z is None:
        units = max(n_paths // 2, 2) if antithetic else max(n_paths, 2)
        z = np.random.default_rng(seed).standard_normal((units, m))
    elif z.ndim != 2 or z.shape[1] != m:
        raise ValueError("z phai co shape (n, so fixing tuong lai)")
    a_plus, g_plus = _simulate_payoffs(
        w, x0, vol, rate, div_yield, t_expiry, fix, z, esc_sum
    )
    if antithetic:
        a_minus, g_minus = _simulate_payoffs(
            w, x0, vol, rate, div_yield, t_expiry, fix, -z, esc_sum
        )
        y, x = 0.5 * (a_plus + a_minus), 0.5 * (g_plus + g_minus)
        n_total = 2 * z.shape[0]
    else:
        y, x = a_plus, g_plus
        n_total = z.shape[0]
    beta = 0.0
    if control_variate:
        var_x = float(np.var(x, ddof=1))
        if var_x > 1e-300:
            beta = float(np.cov(y, x, ddof=1)[0, 1]) / var_x
        exact = geometric_asian_price(w, x0, vol, rate, div_yield, t_expiry, fix)
        adj = y - beta * (x - exact)
    else:
        adj = y
    return MCResult(
        float(adj.mean()),
        float(np.std(adj, ddof=1) / math.sqrt(len(adj))),
        n_total,
        beta,
    )


@dataclass(frozen=True)
class WarrantGreeks:
    """Greeks cua 1 CW. delta theo diem CKCS (dV/dS tren 1 CW), vega theo 1.00 vol,
    theta theo nam, rho theo 1.00 lai suat."""

    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
    vanna: float
    vomma: float


def warrant_greeks(
    w: Warrant,
    spot: float,
    vol: float | VolSource,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    method: str = "mm",
    n_paths: int = 40_000,
    seed: int | None = 0,
    spot_bump: float = 0.01,
    vol_bump: float = 0.01,
    rate_bump: float = 1e-4,
    day_bump: float = 1.0 / 365.0,
    dividends: Dividends = (),
) -> WarrantGreeks:
    """Greeks sai phan huu han. Voi method="mc" moi lan dinh gia dung CHUNG so ngau nhien.

    Neu ``vol`` la mat cong, vol duoc giai MOT lan tai (strike, T) roi bump nhu so (sticky-strike).
    """
    vol, _, _ = _model(w, spot, vol, rate, div_yield, t_expiry, fix, dividends)
    z = None
    if method == "mc" and fix.future_times:
        units = max(n_paths // 2, 2)
        z = np.random.default_rng(seed).standard_normal((units, len(fix.future_times)))
    elif method not in ("mm", "mc"):
        raise ValueError("method phai la 'mm' hoac 'mc'")

    def val(
        s: float = spot,
        v: float = vol,
        r: float = rate,
        t: float = t_expiry,
        f: FixingSet = fix,
    ) -> float:
        if method == "mm":
            return mm_price(w, s, v, r, div_yield, t, f, dividends)
        return mc_price(w, s, v, r, div_yield, t, f, z=z, dividends=dividends).price

    hs = spot_bump * spot
    hv = min(vol_bump, 0.5 * vol) if vol > 0 else vol_bump
    v0 = val()
    up, dn = val(s=spot + hs), val(s=spot - hs)
    vup, vdn = val(v=vol + hv), val(v=max(vol - hv, 0.0))
    cross = (
        val(s=spot + hs, v=vol + hv)
        - val(s=spot + hs, v=vol - hv)
        - val(s=spot - hs, v=vol + hv)
        + val(s=spot - hs, v=vol - hv)
    ) / (4.0 * hs * hv)
    dt = min(day_bump, t_expiry)
    theta = (val(t=t_expiry - dt, f=fix.shifted(dt)) - v0) / dt if dt > 0 else 0.0
    rho = (val(r=rate + rate_bump) - val(r=rate - rate_bump)) / (2.0 * rate_bump)
    return WarrantGreeks(
        price=v0,
        delta=(up - dn) / (2.0 * hs),
        gamma=(up - 2.0 * v0 + dn) / hs**2,
        vega=(vup - vdn) / (2.0 * hv),
        theta=theta,
        rho=rho,
        vanna=cross,
        vomma=(vup - 2.0 * v0 + vdn) / hv**2,
    )


def implied_vol_warrant(
    market_price: float,
    w: Warrant,
    spot: float,
    rate: float,
    div_yield: float,
    t_expiry: float,
    fix: FixingSet,
    vol_min: float = 1e-4,
    vol_max: float = 5.0,
    dividends: Dividends = (),
) -> float:
    """IV cua CW (khop gia thi truong bang moment matching). Bao loi khi gia ngoai bien."""
    lo = mm_price(w, spot, vol_min, rate, div_yield, t_expiry, fix, dividends)
    hi = mm_price(w, spot, vol_max, rate, div_yield, t_expiry, fix, dividends)
    if not math.isfinite(market_price) or market_price <= lo:
        raise PriceBoundsError(
            f"gia CW {market_price} <= gia tri noi tai/vol toi thieu {lo}: khong co IV"
        )
    if market_price >= hi:
        raise PriceBoundsError(
            f"gia CW {market_price} >= gia tai vol_max {hi}: khong co IV"
        )
    return float(
        brentq(
            lambda v: (
                mm_price(w, spot, v, rate, div_yield, t_expiry, fix, dividends)
                - market_price
            ),
            vol_min,
            vol_max,
            xtol=1e-12,
            rtol=1e-12,
            maxiter=200,
        )
    )


@dataclass(frozen=True)
class BreakEven:
    price: float  # gia thanh toan (trung binh) can dat de hoa von
    move_pct: float  # % thay doi so voi spot
    gearing: float  # S / (n * P)


def breakeven(w: Warrant, spot: float, cw_price: float) -> BreakEven:
    """Diem hoa von luc dao han: call K + n P ; put K - n P (bo qua phi giao dich)."""
    if cw_price <= 0 or spot <= 0:
        raise ValueError("gia phai duong")
    cost = w.ratio * cw_price
    price = w.strike + cost if w.is_call else w.strike - cost
    return BreakEven(price, price / spot - 1.0, spot / cost)


@dataclass(frozen=True)
class Richness:
    implied_vol: float
    reference_vol: float
    spread: float  # IV - vol tham chieu
    ratio: float
    z_score: float | None
    label: str  # "rich" | "cheap" | "fair"


def richness(
    implied_vol: float,
    reference_vol: float,
    reference_std: float | None = None,
    tolerance: float = 0.02,
) -> Richness:
    """Do dat/re = IV thi truong so voi bien dong lich su hoac du bao GARCH (truyen vao)."""
    if reference_vol <= 0:
        raise ValueError("reference_vol phai duong")
    spread = implied_vol - reference_vol
    z = spread / reference_std if reference_std else None
    label = "rich" if spread > tolerance else "cheap" if spread < -tolerance else "fair"
    return Richness(
        implied_vol, reference_vol, spread, implied_vol / reference_vol, z, label
    )


def adjust_for_dividend(w: Warrant, new_strike: float, new_ratio: float) -> Warrant:
    """Ap dung dieu chinh quyen loi (co tuc/thuong co phieu): gia thuc hien va ty le moi do to chuc
    phat hanh cong bo (truyen vao, khong tu suy ra)."""
    return replace(w, strike=new_strike, ratio=new_ratio)
