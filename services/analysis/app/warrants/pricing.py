"""Pricing, Greeks and implied volatility of a HOSE covered warrant (European call, cash settled).

Time is ACT/365 in calendar days for volatility, drift and discounting; ``rate``
and ``dividend_yield`` are continuously compounded. Prices are VND per warrant.

Two models:
- ``bs_call``: Black-Scholes on one share to maturity, divided by the conversion
  ratio (the plain reference).
- ``WarrantModel.price``: the payoff on the five-session settlement average.
  Closes already fixed enter as a known sum; the average of the remaining ones is
  approximated as lognormal with its first two risk-neutral moments matched
  (Levy). ``monte_carlo_price`` checks it with a fixed seed.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from math import erf, exp, isfinite, log, log1p, expm1, pi, sqrt

DAYS_PER_YEAR = 365.0
VOL_MIN = 0.001
VOL_MAX = 5.0
DAY = 1.0 / DAYS_PER_YEAR


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def norm_pdf(x: float) -> float:
    return exp(-0.5 * x * x) / sqrt(2.0 * pi)


def black(forward: float, strike: float, total_vol: float, discount: float) -> float:
    """Discounted call on a lognormal forward; a nonpositive strike is exercised for sure."""
    if strike <= 0 or total_vol < 1e-12:
        return discount * max(forward - strike, 0.0)
    d1 = log(forward / strike) / total_vol + total_vol / 2
    return discount * max(forward * norm_cdf(d1) - strike * norm_cdf(d1 - total_vol), 0.0)


def bs_call(spot: float, strike: float, vol: float, years: float, rate: float,
            dividend_yield: float = 0.0, ratio: float = 1.0) -> float:
    """Black-Scholes call per warrant: BS(S, K, ...) / ratio."""
    years = max(years, 0.0)
    forward = spot * exp((rate - dividend_yield) * years)
    return black(forward, strike, vol * sqrt(years), exp(-rate * years)) / ratio


@dataclass(frozen=True)
class BSGreeks:
    """Analytic Black-Scholes Greeks per warrant (theta per calendar day, vega and rho per point)."""

    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


def bs_greeks(spot: float, strike: float, vol: float, years: float, rate: float,
              dividend_yield: float = 0.0, ratio: float = 1.0) -> BSGreeks:
    if years <= 0 or vol <= 0:
        raise ValueError("Greeks need time and volatility")
    root = sqrt(years)
    d1 = (log(spot / strike) + (rate - dividend_yield + vol * vol / 2) * years) / (vol * root)
    d2 = d1 - vol * root
    carry, disc = exp(-dividend_yield * years), exp(-rate * years)
    theta = (-spot * carry * norm_pdf(d1) * vol / (2 * root) - rate * strike * disc * norm_cdf(d2)
             + dividend_yield * spot * carry * norm_cdf(d1))
    return BSGreeks(
        delta=carry * norm_cdf(d1) / ratio,
        gamma=carry * norm_pdf(d1) / (spot * vol * root) / ratio,
        vega=spot * carry * norm_pdf(d1) * root / 100 / ratio,
        theta=theta / DAYS_PER_YEAR / ratio,
        rho=strike * years * disc * norm_cdf(d2) / 100 / ratio,
    )


@dataclass(frozen=True)
class Fixing:
    """One of the five settlement closes: ``years`` from now, ``close`` once it is known."""

    years: float
    close: float | None = None


@dataclass(frozen=True)
class WarrantModel:
    spot: float  # underlying, VND
    strike: float  # VND
    ratio: float  # warrants per share
    years: float  # to maturity (payment date for discounting)
    rate: float
    fixings: tuple[Fixing, ...] = field(default=())
    dividend_yield: float = 0.0

    def __post_init__(self) -> None:
        if self.spot <= 0 or self.strike <= 0 or self.ratio <= 0 or not isfinite(self.rate):
            raise ValueError("spot, strike and ratio must be positive and rate finite")
        if not self.fixings:
            object.__setattr__(self, "fixings", (Fixing(max(self.years, 0.0)),))

    @property
    def known_sum(self) -> float:
        return sum(f.close for f in self.fixings if f.close is not None)

    @property
    def pending(self) -> tuple[float, ...]:
        return tuple(max(f.years, 0.0) for f in self.fixings if f.close is None)

    @property
    def has_time_value(self) -> bool:
        return any(t > 0 for t in self.pending)

    def effective_strike(self) -> float:
        """Strike the average of the pending closes must beat: K - known_sum / n."""
        return self.strike - self.known_sum / len(self.fixings)

    def price(self, vol: float) -> float:
        """Moment-matched price per warrant of the payoff max(A - K, 0) / N."""
        n = len(self.fixings)
        disc = exp(-self.rate * max(self.years, 0.0))
        k_eff = self.effective_strike()
        forwards = [(t, self.spot * exp((self.rate - self.dividend_yield) * t) / n) for t in self.pending]
        if not forwards:
            return disc * max(-k_eff, 0.0) / self.ratio
        mean = sum(f for _, f in forwards)
        var = sum(fa * fb * expm1(vol * vol * min(ta, tb)) for ta, fa in forwards for tb, fb in forwards)
        return black(mean, k_eff, sqrt(log1p(var / (mean * mean))), disc) / self.ratio

    def plain_price(self, vol: float) -> float:
        return bs_call(self.spot, self.strike, vol, self.years, self.rate, self.dividend_yield, self.ratio)

    def with_spot(self, spot: float) -> WarrantModel:
        return replace(self, spot=spot)

    def with_rate(self, rate: float) -> WarrantModel:
        return replace(self, rate=rate)

    def after_days(self, days: float) -> WarrantModel:
        """The same warrant ``days`` calendar days later with the spot unchanged; a pending
        fixing that falls due is fixed at the current spot."""
        dt = days / DAYS_PER_YEAR
        fixings = tuple(
            f if f.close is not None else (Fixing(0.0, self.spot) if f.years - dt <= 0 else Fixing(f.years - dt))
            for f in self.fixings)
        return replace(self, years=max(self.years - dt, 0.0), fixings=fixings)


def monte_carlo_price(model: WarrantModel, vol: float, pairs: int = 20000, seed: int = 10007) -> tuple[float, float]:
    """Antithetic Monte Carlo of the average payoff per warrant: (mean, standard error)."""
    n = len(model.fixings)
    fixed = model.known_sum
    times = sorted(model.pending)
    disc = exp(-model.rate * max(model.years, 0.0)) / model.ratio
    if not times:
        return disc * max(fixed / n - model.strike, 0.0), 0.0
    steps, prev = [], 0.0
    for t in times:
        dt = t - prev
        steps.append(((model.rate - model.dividend_yield - vol * vol / 2) * dt, vol * sqrt(dt)))
        prev = t
    rng = random.Random(seed)
    mean = m2 = 0.0
    for i in range(1, pairs + 1):
        up = down = model.spot
        sum_up = sum_down = fixed
        for drift, scale in steps:
            shock = scale * rng.gauss(0.0, 1.0)
            up *= exp(drift + shock)
            down *= exp(drift - shock)
            sum_up += up
            sum_down += down
        x = disc * (max(sum_up / n - model.strike, 0.0) + max(sum_down / n - model.strike, 0.0)) / 2
        delta = x - mean
        mean += delta / i
        m2 += delta * (x - mean)
    return mean, sqrt(m2 / (pairs - 1) / pairs)


@dataclass(frozen=True)
class Greeks:
    """Per warrant: delta and gamma per VND of the underlying, vega per volatility point,
    theta per calendar day, rho per rate point."""

    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


def greeks(model: WarrantModel, vol: float) -> Greeks:
    """Central finite differences on the moment-matched price."""
    h = model.spot * 1e-3
    up, mid, down = model.with_spot(model.spot + h).price(vol), model.price(vol), model.with_spot(model.spot - h).price(vol)
    dv, dr = 1e-3, 1e-4
    vega = (model.price(vol + dv) - model.price(max(vol - dv, 1e-6))) / (vol + dv - max(vol - dv, 1e-6)) / 100
    rho = (model.with_rate(model.rate + dr).price(vol) - model.with_rate(model.rate - dr).price(vol)) / (2 * dr) / 100
    theta = model.after_days(1).price(vol) - mid if model.years > 0 else 0.0
    return Greeks((up - down) / (2 * h), (up - 2 * mid + down) / (h * h), vega, theta, rho)


@dataclass(frozen=True)
class ImpliedVol:
    vol: float | None
    method: str | None  # newton or bisection
    iterations: int
    code: str | None  # failure code when vol is None


def implied_vol(model: WarrantModel, target: float | None, *, guess: float = 0.3, tol: float = 1e-7,
                price_fn: Callable[[float], float] | None = None) -> ImpliedVol:
    """Volatility at which the model price equals ``target`` (VND per warrant).

    Newton from ``guess`` with a numerical vega; falls back to bisection on
    [VOL_MIN, VOL_MAX] when vega vanishes, a step leaves the bracket or Newton
    does not converge in 50 steps. Failure codes: IV_NO_PRICE, IV_NO_TIME_VALUE,
    IV_BELOW_INTRINSIC (target at or below the price at VOL_MIN, i.e. the
    discounted intrinsic value), IV_ABOVE_UPPER (target at or above the price at
    VOL_MAX or the share value S/N).
    """
    price = price_fn or model.price
    if target is None or not isfinite(target) or target <= 0:
        return ImpliedVol(None, None, 0, "IV_NO_PRICE")
    if price_fn is None and not model.has_time_value:
        return ImpliedVol(None, None, 0, "IV_NO_TIME_VALUE")
    low, high = price(VOL_MIN), price(VOL_MAX)
    if target <= low:
        return ImpliedVol(None, None, 0, "IV_BELOW_INTRINSIC")
    if target >= high or target >= model.spot / model.ratio:
        return ImpliedVol(None, None, 0, "IV_ABOVE_UPPER")
    scale = max(target, 1.0) * tol
    vol = guess
    for i in range(1, 51):
        diff = price(vol) - target
        if abs(diff) < scale:
            return ImpliedVol(vol, "newton", i, None)
        h = 1e-4
        vega = (price(vol + h) - price(vol - h)) / (2 * h) if vol > h else 0.0
        if vega < 1e-10:
            break
        step = vol - diff / vega
        if not VOL_MIN < step < VOL_MAX:
            break
        vol = step
    lo, hi = VOL_MIN, VOL_MAX
    for i in range(1, 201):
        mid = (lo + hi) / 2
        diff = price(mid) - target
        if abs(diff) < scale or hi - lo < 1e-10:
            return ImpliedVol(mid, "bisection", i, None)
        if diff > 0:
            hi = mid
        else:
            lo = mid
    return ImpliedVol((lo + hi) / 2, "bisection", 200, None)


@dataclass(frozen=True)
class MarketMetrics:
    intrinsic: float  # max(S - K, 0) / N, VND per warrant
    time_value: float
    moneyness: float  # S / K
    break_even: float  # K + P N, VND per share
    premium: float  # (P N + K - S) / S
    gearing: float  # S / (P N)
    effective_gearing: float | None  # gearing x share delta


def market_metrics(spot: float, strike: float, ratio: float, price: float,
                   delta_per_warrant: float | None) -> MarketMetrics:
    if price <= 0:
        raise ValueError("market price must be positive")
    paid = price * ratio
    gearing = spot / paid
    intrinsic = max(spot - strike, 0.0) / ratio
    return MarketMetrics(
        intrinsic=intrinsic,
        time_value=price - intrinsic,
        moneyness=spot / strike,
        break_even=strike + paid,
        premium=(paid + strike - spot) / spot,
        gearing=gearing,
        effective_gearing=gearing * delta_per_warrant * ratio if delta_per_warrant is not None else None,
    )


def historical_vol(closes: Sequence[float], window: int = 60, limit_move: float = 0.075) -> tuple[float | None, int]:
    """Annualized close-to-close volatility over the last ``window`` returns (x sqrt(252)).

    Returns beyond the daily price limit plus a margin are taken as unadjusted
    corporate-action gaps and left out; their count is returned with the vol.
    """
    tail = [c for c in closes if c > 0][-(window + 1):]
    rets = [log(b / a) for a, b in zip(tail, tail[1:])]
    cap = log(1 + limit_move)
    kept = [r for r in rets if abs(r) <= cap]
    dropped = len(rets) - len(kept)
    if len(kept) < max(10, int(0.8 * window)):
        return None, dropped
    mean = sum(kept) / len(kept)
    var = sum((r - mean) ** 2 for r in kept) / (len(kept) - 1)
    return sqrt(var * 252), dropped
