"""Walk-forward chon bien the ORB (ORB15/30 x stop opposite/mid) bang Sharpe tap train.

Moi fold: chon bien the co Sharpe train cao nhat, danh gia tren cua so test tiep theo (OOS), roi
truot cua so. Bao cao OOS gop lai (Sharpe, NW t, max drawdown tren ky quy) va Deflated Sharpe
theo so bien the da thu (``n_trials``). Quyet dinh o fold chi dung du lieu train.

Ngay dao han / cuon hop dong xu ly bang ``SpecialDayPolicy`` (cau hinh, mac dinh bo qua ngay dao han
vi gia thanh toan binh quan 30 phut cuoi lam meo nhung nen cuoi phien). Phi VSDC qua dem khong ap dung
vi ORB luon dong trong ngay.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

import numpy as np
import pandas as pd

from ..calendar import TradingCalendar
from ..rules import VN30F, FuturesSpec
from .orb import OrbConfig, daily_pnl, run_orb
from .stats import DSR, deflated_sharpe, max_drawdown_on_margin, nw_t, sharpe


class SpecialDayPolicy(StrEnum):
    INCLUDE = "include"
    SKIP_EXPIRY = "skip_expiry"
    SKIP_ROLL = "skip_roll"
    SKIP_BOTH = "skip_both"


@dataclass(frozen=True)
class OrbVariant:
    range_minutes: int = 15
    stop: str = "opposite"

    @property
    def name(self) -> str:
        return f"ORB{self.range_minutes}_{self.stop}"

    def config(self) -> OrbConfig:
        return OrbConfig(range_minutes=self.range_minutes, stop=self.stop)  # type: ignore[arg-type]


DEFAULT_VARIANTS = tuple(
    OrbVariant(r, s) for r in (15, 30) for s in ("opposite", "mid")
)


def special_days(
    start: date,
    end: date,
    calendar: TradingCalendar,
    policy: SpecialDayPolicy,
    spec: FuturesSpec = VN30F,
) -> set[date]:
    """Ngay dao han va/hoac phien cuon can bo qua theo ``policy``."""
    if policy is SpecialDayPolicy.INCLUDE:
        return set()
    expiries = calendar.expiries_between(start, end)
    out: set[date] = set()
    if policy in (SpecialDayPolicy.SKIP_EXPIRY, SpecialDayPolicy.SKIP_BOTH):
        out |= set(expiries)
    if policy in (SpecialDayPolicy.SKIP_ROLL, SpecialDayPolicy.SKIP_BOTH):
        out |= {
            calendar.roll_date(e, spec.roll_after_expiry_trading_days) for e in expiries
        }
    return out


@dataclass(frozen=True)
class Fold:
    train_start: date
    train_end: date
    test_start: date
    test_end: date
    variant: str
    train_sharpe: float
    test_sharpe: float
    n_test_days: int


@dataclass(frozen=True)
class WalkForwardResult:
    folds: list[Fold]
    oos_returns: pd.Series = field(
        repr=False
    )  # loi nhuan ngay OOS (net_pts / gia mo cua)
    oos_pnl_pts: pd.Series = field(repr=False)
    oos_sharpe: float
    oos_nw_t: float
    oos_max_dd_margin: float
    dsr: DSR | None
    n_trials: int
    variant_counts: dict[str, int]
    full_sample_sharpe: dict[str, float]


def variant_daily_returns(
    bars: pd.DataFrame,
    variant: OrbVariant,
    spec: FuturesSpec,
    skip: set[date],
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """(loi nhuan ngay, pnl diem ngay, gia mo cua ngay) cua mot bien the tren moi ngay co du lieu."""
    days = pd.DatetimeIndex(sorted(bars.index.normalize().unique()))
    price = bars["open"].groupby(bars.index.normalize()).first().reindex(days)
    trades = run_orb(bars, variant.config(), spec, skip_dates=skip)
    pnl = daily_pnl(trades, days)
    return pnl / price, pnl, price


def walk_forward_orb(
    bars: pd.DataFrame,
    calendar: TradingCalendar,
    train_days: int = 500,
    test_days: int = 125,
    variants: Sequence[OrbVariant] = DEFAULT_VARIANTS,
    spec: FuturesSpec = VN30F,
    policy: SpecialDayPolicy = SpecialDayPolicy.SKIP_EXPIRY,
    n_trials: int | None = None,
) -> WalkForwardResult:
    """Walk-forward cuon (train -> test, buoc = ``test_days``)."""
    if len(variants) < 1 or train_days < 20 or test_days < 5:
        raise ValueError("can >= 1 bien the, train_days >= 20, test_days >= 5")
    days = pd.DatetimeIndex(sorted(bars.index.normalize().unique()))
    if len(days) < train_days + test_days:
        raise ValueError("khong du ngay cho 1 fold walk-forward")
    skip = special_days(days[0].date(), days[-1].date(), calendar, policy, spec)
    rets, pnls = {}, {}
    price = None
    for v in variants:
        r, p, price = variant_daily_returns(bars, v, spec, skip)
        rets[v.name], pnls[v.name] = r, p
    folds: list[Fold] = []
    oos_r, oos_p = [], []
    start = 0
    while start + train_days + test_days <= len(days):
        tr = days[start : start + train_days]
        te = days[start + train_days : start + train_days + test_days]
        scores = {name: sharpe(r.loc[tr].to_numpy()) for name, r in rets.items()}
        best = max(scores, key=lambda k: scores[k])
        oos_r.append(rets[best].loc[te])
        oos_p.append(pnls[best].loc[te])
        folds.append(
            Fold(
                tr[0].date(),
                tr[-1].date(),
                te[0].date(),
                te[-1].date(),
                best,
                scores[best],
                sharpe(rets[best].loc[te].to_numpy()),
                len(te),
            )
        )
        start += test_days
    oos = pd.concat(oos_r)
    oos_pts = pd.concat(oos_p)
    x = oos.to_numpy()
    full = {n: sharpe(r.to_numpy()) for n, r in rets.items()}
    trials = n_trials if n_trials is not None else len(variants)
    dsr = None
    if trials >= 2 and x.std() > 0:
        per_period = np.array(
            [r.mean() / r.std() for r in rets.values() if r.std() > 0]
        )
        var = float(np.var(per_period)) if len(per_period) > 1 else 1e-8
        try:
            dsr = deflated_sharpe(x, trials, max(var, 1e-12))
        except ValueError:
            dsr = None
    counts: dict[str, int] = {}
    for f in folds:
        counts[f.variant] = counts.get(f.variant, 0) + 1
    return WalkForwardResult(
        folds=folds,
        oos_returns=oos,
        oos_pnl_pts=oos_pts,
        oos_sharpe=sharpe(x),
        oos_nw_t=nw_t(x) if x.std() > 0 else 0.0,
        oos_max_dd_margin=max_drawdown_on_margin(
            oos_pts.to_numpy(),
            price.loc[oos.index].to_numpy(),
            spec.initial_margin_rate,
        ),
        dsr=dsr,
        n_trials=trials,
        variant_counts=counts,
        full_sample_sharpe=full,
    )
