"""Bang danh gia CW: ham thuan nhan danh sach CW va boi canh thi truong.

Moi dong: premium, don bay (S/(n P)) va don bay hieu dung (delta * S / (P * ratio), delta tren 1 co phieu),
diem hoa von, IV so voi vol lich su/GARCH (percentile -> dat/re), ngay con lai, xac suat ITM rui ro trung tinh.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from scipy.stats import percentileofscore

from .calendar import TradingCalendar, year_fraction
from .vanilla import PriceBoundsError
from .warrants import (
    Dividends,
    Warrant,
    breakeven,
    fixing_set,
    implied_vol_warrant,
    itm_probability,
    warrant_greeks,
)


@dataclass(frozen=True)
class CwListing:
    symbol: str
    warrant: Warrant
    expiry: date
    market_price: float
    known_closes: Mapping[date, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ScreenContext:
    asof: date
    spot: float
    rate: float
    div_yield: float
    calendar: TradingCalendar
    hist_vols: Sequence[float]  # mau vol lich su/GARCH truyen vao (vd. chuoi HV cuon)
    reference_vol: float | None = (
        None  # diem tham chieu (vd. du bao GARCH); mac dinh = trung vi mau
    )
    dividends: Dividends = ()
    cheap_percentile: float = 20.0
    rich_percentile: float = 80.0


@dataclass(frozen=True)
class CwRow:
    symbol: str
    status: str  # ok | expired | invalid_price | no_iv | missing_fixings
    market_price: float
    calendar_days: int
    trading_days: int
    premium: float | None = None
    leverage: float | None = None
    effective_leverage: float | None = None
    delta: float | None = None
    breakeven_price: float | None = None
    breakeven_pct: float | None = None
    implied_vol: float | None = None
    reference_vol: float | None = None
    vol_spread: float | None = None
    iv_percentile: float | None = None
    valuation: str | None = None  # "rich" | "cheap" | "fair"
    prob_itm: float | None = None


def _row(item: CwListing, ctx: ScreenContext, ref_vol: float) -> CwRow:
    cal_days = (item.expiry - ctx.asof).days
    trd_days = max(ctx.calendar.trading_days_between(ctx.asof, item.expiry), 0)
    base = {
        "symbol": item.symbol,
        "market_price": item.market_price,
        "calendar_days": cal_days,
        "trading_days": trd_days,
    }
    if cal_days <= 0:
        return CwRow(status="expired", **base)
    if not np.isfinite(item.market_price) or item.market_price <= 0:
        return CwRow(status="invalid_price", **base)
    w = item.warrant
    t = year_fraction(ctx.asof, item.expiry, ctx.calendar.rules.year_basis)
    try:
        fix = fixing_set(ctx.asof, item.expiry, ctx.calendar, item.known_closes)
    except ValueError:
        return CwRow(status="missing_fixings", **base)
    be = breakeven(w, ctx.spot, item.market_price)
    premium = be.move_pct if w.is_call else -be.move_pct
    try:
        iv = implied_vol_warrant(
            item.market_price,
            w,
            ctx.spot,
            ctx.rate,
            ctx.div_yield,
            t,
            fix,
            dividends=ctx.dividends,
        )
    except PriceBoundsError:
        return CwRow(
            status="no_iv",
            premium=premium,
            leverage=be.gearing,
            breakeven_price=be.price,
            breakeven_pct=be.move_pct,
            **base,
        )
    g = warrant_greeks(
        w, ctx.spot, iv, ctx.rate, ctx.div_yield, t, fix, dividends=ctx.dividends
    )
    delta_share = g.delta * w.ratio
    pct = float(percentileofscore(np.asarray(ctx.hist_vols, float), iv, kind="weak"))
    label = (
        "rich"
        if pct >= ctx.rich_percentile
        else "cheap"
        if pct <= ctx.cheap_percentile
        else "fair"
    )
    return CwRow(
        status="ok",
        premium=premium,
        leverage=be.gearing,
        effective_leverage=delta_share * ctx.spot / (item.market_price * w.ratio),
        delta=delta_share,
        breakeven_price=be.price,
        breakeven_pct=be.move_pct,
        implied_vol=iv,
        reference_vol=ref_vol,
        vol_spread=iv - ref_vol,
        iv_percentile=pct,
        valuation=label,
        prob_itm=itm_probability(
            w, ctx.spot, iv, ctx.rate, ctx.div_yield, t, fix, ctx.dividends
        ),
        **base,
    )


def screen_cw(
    listings: Sequence[CwListing],
    ctx: ScreenContext,
    sort_by: str = "iv_percentile",
    descending: bool = False,
) -> list[CwRow]:
    """Danh gia tung CW; dong khong tinh duoc (het han, gia loi, khong co IV) xep cuoi."""
    if len(ctx.hist_vols) == 0:
        raise ValueError("hist_vols khong duoc rong")
    if ctx.spot <= 0:
        raise ValueError("spot phai duong")
    ref = (
        ctx.reference_vol
        if ctx.reference_vol is not None
        else float(np.median(ctx.hist_vols))
    )
    rows = [_row(it, ctx, ref) for it in listings]
    if rows and not hasattr(rows[0], sort_by):
        raise ValueError(f"cot khong ton tai: {sort_by}")
    ok = [r for r in rows if getattr(r, sort_by) is not None]
    rest = [r for r in rows if getattr(r, sort_by) is None]
    ok.sort(key=lambda r: getattr(r, sort_by), reverse=descending)
    return ok + rest
