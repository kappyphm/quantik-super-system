"""Quyen chon chau Au: Black-Scholes-Merton (ty suat co tuc) va Black-76; Greeks giai tich; IV."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from scipy.optimize import brentq
from scipy.special import ndtr

_SQRT2PI = math.sqrt(2.0 * math.pi)


def _pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / _SQRT2PI


def _cdf(x: float) -> float:
    return float(ndtr(x))


class PriceBoundsError(ValueError):
    """Gia thi truong nam ngoai bien khong arbitrage nen khong co IV."""


@dataclass(frozen=True)
class Greeks:
    """Greeks giai tich tho: vega theo 1.00 vol, theta theo nam, rho theo 1.00 lai suat.

    vanna = d(delta)/d(vol) ; vomma = d(vega)/d(vol) ; charm = d(delta)/d(thoi gian troi qua).
    """

    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
    vanna: float
    vomma: float
    charm: float

    def scaled(self) -> Greeks:
        """Don vi thuc hanh: vega/vanna theo 1 diem vol, vomma theo diem vol^2,
        theta/charm theo ngay, rho theo 1% lai suat."""
        return replace(
            self,
            vega=self.vega / 100.0,
            vanna=self.vanna / 100.0,
            vomma=self.vomma / 10_000.0,
            theta=self.theta / 365.0,
            charm=self.charm / 365.0,
            rho=self.rho / 100.0,
        )


def _validate(s: float, k: float, t: float, vol: float) -> None:
    if s <= 0 or k <= 0:
        raise ValueError("spot/forward va strike phai duong")
    if t < 0 or vol < 0:
        raise ValueError("t va vol phai khong am")


def _core(
    s: float, k: float, t: float, vol: float, r: float, b: float, is_call: bool
) -> Greeks:
    """Mo hinh tong quat voi carry b (Haug). BSM: b=r-q; Black-76: b=0, s=forward. rho gan sau."""
    _validate(s, k, t, vol)
    sign = 1.0 if is_call else -1.0
    carry_disc = math.exp((b - r) * t)
    df = math.exp(-r * t)
    if t == 0 or vol == 0:
        fwd = s * math.exp(b * t)
        intrinsic = max(sign * (fwd - k), 0.0)
        itm = sign * (fwd - k) > 0
        return Greeks(
            df * intrinsic,
            sign * carry_disc if itm else 0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        )
    rt = math.sqrt(t)
    sv = vol * rt
    d1 = (math.log(s / k) + (b + 0.5 * vol * vol) * t) / sv
    d2 = d1 - sv
    pdf = _pdf(d1)
    nd1, nd2 = _cdf(sign * d1), _cdf(sign * d2)
    price = sign * (s * carry_disc * nd1 - k * df * nd2)
    delta = sign * carry_disc * nd1
    gamma = carry_disc * pdf / (s * sv)
    vega = s * carry_disc * pdf * rt
    theta = (
        -s * carry_disc * pdf * vol / (2.0 * rt)
        - sign * (b - r) * s * carry_disc * nd1
        - sign * r * k * df * nd2
    )
    vanna = -carry_disc * pdf * d2 / vol
    vomma = vega * d1 * d2 / vol
    charm = -carry_disc * (pdf * (b / sv - d2 / (2.0 * t)) + sign * (b - r) * nd1)
    return Greeks(price, delta, gamma, vega, theta, 0.0, vanna, vomma, charm)


def bsm_greeks(
    spot: float,
    strike: float,
    t: float,
    vol: float,
    rate: float,
    div_yield: float = 0.0,
    is_call: bool = True,
) -> Greeks:
    g = _core(spot, strike, t, vol, rate, rate - div_yield, is_call)
    sign = 1.0 if is_call else -1.0
    if t == 0 or vol == 0:
        return g
    rt = math.sqrt(t)
    d2 = (math.log(spot / strike) + (rate - div_yield - 0.5 * vol * vol) * t) / (
        vol * rt
    )
    rho = sign * strike * t * math.exp(-rate * t) * _cdf(sign * d2)
    return replace(g, rho=rho)


def black76_greeks(
    forward: float,
    strike: float,
    t: float,
    vol: float,
    rate: float,
    is_call: bool = True,
) -> Greeks:
    """Greeks theo gia tuong lai F (delta = dV/dF). rho = -t V (F co dinh)."""
    g = _core(forward, strike, t, vol, rate, 0.0, is_call)
    return replace(g, rho=-t * g.price)


def bsm_price(
    spot: float,
    strike: float,
    t: float,
    vol: float,
    rate: float,
    div_yield: float = 0.0,
    is_call: bool = True,
) -> float:
    return bsm_greeks(spot, strike, t, vol, rate, div_yield, is_call).price


def black76_price(
    forward: float,
    strike: float,
    t: float,
    vol: float,
    rate: float,
    is_call: bool = True,
) -> float:
    return _core(forward, strike, t, vol, rate, 0.0, is_call).price


# --- put-call parity -----------------------------------------------
def parity_residual(
    call: float, put: float, forward: float, strike: float, discount: float
) -> float:
    """C - P - DF (F - K); bang 0 khi khong arbitrage."""
    return call - put - discount * (forward - strike)


def put_from_call(call: float, forward: float, strike: float, discount: float) -> float:
    return call - discount * (forward - strike)


def call_from_put(put: float, forward: float, strike: float, discount: float) -> float:
    return put + discount * (forward - strike)


# --- implied vol ---------------------------------------------------
def price_bounds(
    forward: float, strike: float, discount: float, is_call: bool
) -> tuple[float, float]:
    """(can duoi, can tren) khong arbitrage cua gia quyen chon chau Au."""
    if is_call:
        return discount * max(forward - strike, 0.0), discount * forward
    return discount * max(strike - forward, 0.0), discount * strike


def implied_vol_forward(
    price: float,
    forward: float,
    strike: float,
    t: float,
    discount: float,
    is_call: bool = True,
    vol_max: float = 10.0,
    vol_min: float = 1e-6,
) -> float:
    """IV Black tren forward & he so chiet khau; Brent co kiem tra bien khong arbitrage."""
    if t <= 0:
        raise ValueError("t phai duong de co IV")
    if forward <= 0 or strike <= 0 or discount <= 0:
        raise ValueError("forward, strike, discount phai duong")
    lo, hi = price_bounds(forward, strike, discount, is_call)
    if not math.isfinite(price):
        raise PriceBoundsError("gia khong huu han")
    if price <= lo:
        raise PriceBoundsError(
            f"gia {price} <= can duoi khong arbitrage {lo}: khong co IV"
        )
    if price >= hi:
        raise PriceBoundsError(
            f"gia {price} >= can tren khong arbitrage {hi}: khong co IV"
        )

    sign = 1.0 if is_call else -1.0

    def model(v: float) -> float:
        sv = v * math.sqrt(t)
        d1 = math.log(forward / strike) / sv + 0.5 * sv
        return (
            discount
            * sign
            * (forward * _cdf(sign * d1) - strike * _cdf(sign * (d1 - sv)))
        )

    if model(vol_min) >= price:
        raise PriceBoundsError("gia thap hon gia tri tai vol toi thieu: khong co IV")
    if model(vol_max) <= price:
        raise PriceBoundsError(f"IV vuot qua vol_max={vol_max}")
    return float(
        brentq(
            lambda v: model(v) - price,
            vol_min,
            vol_max,
            xtol=1e-14,
            rtol=1e-13,
            maxiter=200,
        )
    )


def implied_vol_bsm(
    price: float,
    spot: float,
    strike: float,
    t: float,
    rate: float,
    div_yield: float = 0.0,
    is_call: bool = True,
) -> float:
    fwd = spot * math.exp((rate - div_yield) * t)
    return implied_vol_forward(price, fwd, strike, t, math.exp(-rate * t), is_call)


def implied_vol_black76(
    price: float,
    forward: float,
    strike: float,
    t: float,
    rate: float,
    is_call: bool = True,
) -> float:
    return implied_vol_forward(price, forward, strike, t, math.exp(-rate * t), is_call)
