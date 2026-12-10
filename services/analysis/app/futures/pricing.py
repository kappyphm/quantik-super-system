"""Fair value, basis and term structure of index futures.

Fair value follows cost of carry with discrete dividends:
    F* = S * exp(r * tau) - sum(D_i * exp(r * (tau - t_i)))
where tau is the year fraction to the last trading day (calendar days / 365),
D_i are expected index dividend points paid at t_i before expiry and r is the
continuously compounded risk-free rate.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import exp, isfinite, log

DAYS_PER_YEAR = 365.0


@dataclass(frozen=True)
class Dividend:
    days_from_now: int  # calendar days until the index goes ex-dividend
    points: float  # expected index points removed


def fair_value(spot: float, rate: float, days_to_expiry: int, dividends: Sequence[Dividend] = ()) -> float:
    if spot <= 0 or days_to_expiry < 0 or not isfinite(rate):
        raise ValueError("spot must be positive, days nonnegative and rate finite")
    tau = days_to_expiry / DAYS_PER_YEAR
    carried = sum(
        d.points * exp(rate * (tau - d.days_from_now / DAYS_PER_YEAR))
        for d in dividends
        if 0 <= d.days_from_now <= days_to_expiry
    )
    return spot * exp(rate * tau) - carried


@dataclass(frozen=True)
class Basis:
    basis_points: float  # futures - spot
    basis_pct: float
    annualized_basis: float | None  # None within a day of expiry
    fair_value: float
    mispricing_points: float  # futures - fair value
    outside_band: bool  # mispricing exceeds the round-trip arbitrage cost


def basis(
    futures: float, spot: float, rate: float, days_to_expiry: int,
    dividends: Sequence[Dividend] = (), arbitrage_cost_pct: float = 0.004,
) -> Basis:
    """Basis against spot and fair value. ``arbitrage_cost_pct`` is the cost of
    trading the futures and replicating the index, as a fraction of spot."""
    fv = fair_value(spot, rate, days_to_expiry, dividends)
    pts = futures - spot
    ann = (futures / spot - 1) * DAYS_PER_YEAR / days_to_expiry if days_to_expiry >= 1 else None
    mis = futures - fv
    return Basis(pts, pts / spot, ann, fv, mis, abs(mis) > arbitrage_cost_pct * spot)


def implied_carry(futures: float, spot: float, days_to_expiry: int) -> float | None:
    """Annualized carry implied by the futures price (rate minus dividend yield)."""
    if days_to_expiry < 1 or futures <= 0 or spot <= 0:
        return None
    return log(futures / spot) * DAYS_PER_YEAR / days_to_expiry


@dataclass(frozen=True)
class TermPoint:
    series: str
    days_to_expiry: int
    price: float


@dataclass(frozen=True)
class TermStructure:
    state: str  # CONTANGO, BACKWARDATION or MIXED
    front_vs_spot: str  # PREMIUM, DISCOUNT or FLAT
    calendar_spreads: tuple[tuple[str, float, float | None], ...]  # (pair, points, annualized roll yield)


def term_structure(points: Sequence[TermPoint], spot: float) -> TermStructure:
    """Shape of the listed curve ordered by expiry. Roll yield of a pair is the
    annualized return of holding the far leg instead of the near one."""
    if not points:
        raise ValueError("term structure needs at least one contract")
    ordered = sorted(points, key=lambda p: p.days_to_expiry)
    prices = [p.price for p in ordered]
    if all(b > a for a, b in zip(prices, prices[1:])):
        state = "CONTANGO"
    elif all(b < a for a, b in zip(prices, prices[1:])):
        state = "BACKWARDATION"
    else:
        state = "MIXED"
    front = ordered[0].price
    vs_spot = "PREMIUM" if front > spot else "DISCOUNT" if front < spot else "FLAT"
    spreads = []
    for near, far in zip(ordered, ordered[1:]):
        gap = far.days_to_expiry - near.days_to_expiry
        roll = (near.price / far.price - 1) * DAYS_PER_YEAR / gap if gap > 0 else None
        spreads.append((f"{near.series}-{far.series}", far.price - near.price, roll))
    return TermStructure(state, vs_spot, tuple(spreads))
