"""Tradable-universe gate (methodology-spec.md §2.1) and pump-dump score.

The gate runs before any score. Thresholds marked "assumption" come from the
spec as unverified calibration assumptions.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import Prepared
from .factors import max_k_mean, trend_r2
from .market_rules import Exchange


@dataclass(frozen=True, slots=True)
class UniverseConfig:
    min_history: int = 250
    min_price: float = 5_000.0  # VND, assumption
    # Back-adjusted history understates nominal prices. The price floor uses the optional
    # ``raw_close`` column when the source supplies it; otherwise it applies only to bars on or
    # after this date (research: adjusted close ~ nominal after 2025-06-01).
    price_floor_cutoff: dt.date = dt.date(2025, 6, 1)
    min_adv20_value: float = 3e9  # "visible" ranking floor, VND
    min_adv20_value_upcom: float = 5e9  # UPCOM double threshold, assumption
    min_traded_days_20: int = 15  # >=15 of last 20 days traded
    min_traded_ratio_60: float = 0.90
    max_zero_volume_20: int = 2
    max_lock_streak: int = 3
    max_limit_up_days_20: int = 2  # >=3 limit-up days in 20 -> exclude
    max_ret20_without_trend: float = 0.60
    prior_trend_max: float = 0.20  # "no prior trend": return over t-80..t-20 below this
    max_volume_explosion: float = 5.0  # ADV20 / ADV250
    pd_exclude_top_fraction: float = 0.10
    pd_min_universe: int = 10  # decile exclusion needs at least this many survivors


@dataclass(frozen=True, slots=True)
class GateResult:
    symbol: str
    passed: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)


def _max_streak(flags: np.ndarray) -> int:
    best = cur = 0
    for x in flags:
        cur = cur + 1 if x else 0
        best = max(best, cur)
    return best


def tradable_gate(p: Prepared, cfg: UniverseConfig | None = None) -> GateResult:
    """Static gates using data up to the last bar of ``p``."""
    cfg = cfg or UniverseConfig()
    r: list[str] = []
    n = len(p.bars)
    if n < cfg.min_history:
        return GateResult(p.symbol, False, ("INSUFFICIENT_HISTORY",))
    vol = p.bars["volume"].to_numpy(float)
    if "raw_close" in p.bars.columns:
        price_ref: float | None = float(p.bars["raw_close"].iloc[-1])
    elif p.bars.index[-1] >= pd.Timestamp(cfg.price_floor_cutoff):
        price_ref = float(p.bars["close"].iloc[-1])
    else:
        price_ref = None
    if price_ref is not None and price_ref < cfg.min_price:
        r.append("LOW_PRICE")
    adv20 = float(np.median(p.value.iloc[-20:]))
    adv_floor = cfg.min_adv20_value_upcom if p.exchange is Exchange.UPCOM else cfg.min_adv20_value
    if adv20 < adv_floor:
        r.append("LOW_LIQUIDITY")
    if (
        (vol[-20:] > 0).sum() < cfg.min_traded_days_20
        or (vol[-20:] == 0).sum() > cfg.max_zero_volume_20
        or (vol[-60:] > 0).mean() < cfg.min_traded_ratio_60
    ):
        r.append("STALE_OR_ZERO_VOLUME")
    ceil, floor_l = p.ceil.to_numpy()[-20:], p.floor.to_numpy()[-20:]
    if _max_streak(ceil) >= cfg.max_lock_streak:
        r.append("CEILING_LOCK_STREAK")
    if _max_streak(floor_l) >= cfg.max_lock_streak:
        r.append("FLOOR_LOCK_STREAK")
    if ceil.sum() > cfg.max_limit_up_days_20:
        r.append("LIMIT_UP_CLUSTER")
    px = p.price.to_numpy()
    ret20 = px[-1] / px[-21] - 1.0
    prior = px[-21] / px[-81] - 1.0 if n >= 81 else 0.0
    if ret20 > cfg.max_ret20_without_trend and prior < cfg.prior_trend_max:
        r.append("SPIKE_WITHOUT_TREND")
    adv250 = float(np.median(p.value.iloc[-250:]))
    if adv250 > 0 and adv20 / adv250 > cfg.max_volume_explosion:
        r.append("VOLUME_EXPLOSION")
    return GateResult(p.symbol, not r, tuple(r))


def pump_dump_inputs(p: Prepared) -> dict[str, float]:
    """Raw PD components at the last bar: MAX5, abnormal volume AV, limit-up count, -R^2 (60d)."""
    vol = p.bars["volume"].astype(float)
    v250 = vol.iloc[-250:].mean()
    av = float(vol.iloc[-20:].mean() / v250) if v250 > 0 else np.nan
    r2 = float(abs(trend_r2(p.price.iloc[-60:], 60).iloc[-1]))
    return {
        "max5": float(max_k_mean(p.ret.iloc[-21:]).iloc[-1]),
        "av": av,
        "limit_up": float(p.ceil.iloc[-20:].sum()),
        "neg_r2": -r2,
    }


def _z(s: pd.Series) -> pd.Series:
    sd = s.std(ddof=0)
    if not np.isfinite(sd) or sd == 0:
        return s * 0.0
    return (s - s.mean()) / sd


def pump_dump_score(components: pd.DataFrame) -> pd.Series:
    """PD = z(MAX5) + z(AV) + z(limit-up count) + z(-R2). Rows: symbols. NaN components count as 0."""
    z = components[["max5", "av", "limit_up", "neg_r2"]].astype(float).apply(_z).fillna(0.0)
    return z.sum(axis=1)


def apply_universe(
    prepared: Mapping[str, Prepared], cfg: UniverseConfig | None = None
) -> tuple[dict[str, GateResult], pd.Series]:
    """Static gates, then PD top-decile exclusion among survivors. Returns (results, PD scores)."""
    cfg = cfg or UniverseConfig()
    gates = {s: tradable_gate(p, cfg) for s, p in prepared.items()}
    survivors = [s for s, g in gates.items() if g.passed]
    if not survivors:
        return gates, pd.Series(dtype=float)
    comp = pd.DataFrame({s: pump_dump_inputs(prepared[s]) for s in survivors}).T
    pd_score = pump_dump_score(comp)
    k = int(np.ceil(len(survivors) * cfg.pd_exclude_top_fraction))
    if len(survivors) >= cfg.pd_min_universe and k > 0:
        for s in pd_score.nlargest(k).index:
            gates[s] = GateResult(s, False, ("PUMP_DUMP_TOP_DECILE",))
    return gates, pd_score
