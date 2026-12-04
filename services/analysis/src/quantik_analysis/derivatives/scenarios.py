"""Ma tran P&L kich ban (spot x vol x thoi gian) cho danh muc futures + CW + vanilla; delta hedge.

Moi vi the gan voi mot ``underlying`` (khoa chuoi). Cu soc spot la loi nhuan tuong doi, ap cho moi
underlying nhan voi ``betas[underlying]`` (mac dinh 1). Soc vol cong them (diem vol tuyet doi).
Thoi gian troi qua tinh theo ngay lich.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from .rules import VN30F, FuturesSpec
from .vanilla import black76_price, bsm_price
from .warrants import FixingSet, Warrant, mm_price


class Position(Protocol):
    underlying: str

    def value(self, spot_return: float, vol_shift: float, years: float) -> float: ...


@dataclass(frozen=True)
class FuturesPosition:
    """qty co dau (hop dong). Gia tuong lai kich ban: F' = F (1+ret) e^{-c dt}, c = carry ngam dinh."""

    underlying: str
    qty: float
    price: float
    spot: float
    t: float
    spec: FuturesSpec = VN30F

    def value(self, spot_return: float, vol_shift: float, years: float) -> float:
        carry = math.log(self.price / self.spot) / self.t if self.t > 0 else 0.0
        dt = min(years, self.t)
        f = self.price * (1.0 + spot_return) * math.exp(-carry * dt)
        return self.qty * self.spec.multiplier * f


@dataclass(frozen=True)
class VanillaPosition:
    """Quyen chon chau Au chung; ``model`` = "bsm" (underlying la spot) hoac "black76" (la forward)."""

    underlying: str
    qty: float
    level: float  # spot (bsm) hoac gia tuong lai (black76)
    strike: float
    t: float
    vol: float
    rate: float
    is_call: bool = True
    div_yield: float = 0.0
    model: str = "bsm"
    multiplier: float = 1.0

    def value(self, spot_return: float, vol_shift: float, years: float) -> float:
        lvl = self.level * (1.0 + spot_return)
        t = max(self.t - years, 0.0)
        vol = max(self.vol + vol_shift, 1e-6)
        if self.model == "black76":
            p = black76_price(lvl, self.strike, t, vol, self.rate, self.is_call)
        else:
            p = bsm_price(
                lvl, self.strike, t, vol, self.rate, self.div_yield, self.is_call
            )
        return self.qty * self.multiplier * p


@dataclass(frozen=True)
class WarrantPosition:
    """qty chung quyen (gia tri VND moi CW qua moment matching)."""

    underlying: str
    qty: float
    warrant: Warrant
    spot: float
    vol: float
    rate: float
    t: float
    fixings: FixingSet
    div_yield: float = 0.0

    def value(self, spot_return: float, vol_shift: float, years: float) -> float:
        dt = min(years, self.t)
        fix = self.fixings.shifted(dt)
        p = mm_price(
            self.warrant,
            self.spot * (1.0 + spot_return),
            max(self.vol + vol_shift, 1e-6),
            self.rate,
            self.div_yield,
            self.t - dt,
            fix,
        )
        return self.qty * p


@dataclass(frozen=True)
class ScenarioGrid:
    spot_returns: np.ndarray
    vol_shifts: np.ndarray
    day_shifts: np.ndarray
    pnl: np.ndarray = field(repr=False)  # shape (n_spot, n_vol, n_day), VND

    def at_day(self, day_index: int = 0) -> np.ndarray:
        return self.pnl[:, :, day_index]

    def worst(self) -> float:
        return float(self.pnl.min())


def portfolio_value(
    positions: Sequence[Position],
    spot_return: float = 0.0,
    vol_shift: float = 0.0,
    days: float = 0.0,
    betas: Mapping[str, float] | None = None,
) -> float:
    betas = betas or {}
    return sum(
        p.value(spot_return * betas.get(p.underlying, 1.0), vol_shift, days / 365.0)
        for p in positions
    )


def pnl_matrix(
    positions: Sequence[Position],
    spot_returns: Sequence[float],
    vol_shifts: Sequence[float] = (0.0,),
    day_shifts: Sequence[float] = (0.0,),
    betas: Mapping[str, float] | None = None,
) -> ScenarioGrid:
    """P&L (VND) so voi gia tri hien tai cho moi to hop (spot, vol, ngay)."""
    base = portfolio_value(positions, betas=betas)
    sr, vs, ds = (np.asarray(a, float) for a in (spot_returns, vol_shifts, day_shifts))
    out = np.empty((len(sr), len(vs), len(ds)))
    for i, r in enumerate(sr):
        for j, v in enumerate(vs):
            for k, d in enumerate(ds):
                out[i, j, k] = portfolio_value(positions, r, v, d, betas) - base
    return ScenarioGrid(sr, vs, ds, out)


def cash_delta(
    positions: Sequence[Position],
    underlying: str | None = None,
    bump: float = 1e-3,
) -> float:
    """VND thay doi cho moi 1.00 (100%) loi nhuan tuong doi cua underlying (sai phan trung tam)."""
    sel = [p for p in positions if underlying is None or p.underlying == underlying]
    up = portfolio_value(sel, bump)
    dn = portfolio_value(sel, -bump)
    return (up - dn) / (2.0 * bump)


def futures_hedge_ratio(
    positions: Sequence[Position],
    futures_price: float,
    spec: FuturesSpec = VN30F,
    underlying: str | None = None,
    beta: float = 1.0,
) -> float:
    """So hop dong tuong lai (co dau, thuc) de dua delta rong ve 0: -cash_delta / (beta F multiplier)."""
    return -cash_delta(positions, underlying) / (beta * futures_price * spec.multiplier)
