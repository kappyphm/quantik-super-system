"""PASS GATES (methodology-spec.md §3) and display tier.

Tier semantics:
- VERIFIED: every gate evaluated and passed.
- EXPERIMENTAL: the statistical-evidence gates (NW t, mean IC, ICIR) pass but at least one
  other gate failed or could not be evaluated.
- DESCRIPTIVE: otherwise ("descriptive screen, not predictive").
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum


class Tier(StrEnum):
    VERIFIED = "VERIFIED"
    EXPERIMENTAL = "EXPERIMENTAL"
    DESCRIPTIVE = "DESCRIPTIVE"


@dataclass(frozen=True, slots=True)
class GateConfig:
    min_nw_t_composite: float = 3.0
    min_nw_t_single: float = 2.0
    min_mean_ic_21: float = 0.02
    min_icir_monthly: float = 0.3
    min_top_quintile_excess_ew: float = 0.03  # per year, net of costs
    min_top_quintile_excess_index: float = 0.0
    min_oos_to_is_sharpe: float = 0.5
    min_dsr: float = 0.95
    max_pbo: float = 0.2
    min_quantile_rho: float = 0.7
    max_turnover_monthly: float = 1.0  # one-way, 100%/month
    max_dd_ratio: float = 1.2


@dataclass(frozen=True, slots=True)
class GateInputs:
    """Evidence measured by the validation harness. ``None`` means not evaluated."""

    is_composite: bool = False
    nw_t: float | None = None
    mean_ic_21: float | None = None
    icir_monthly: float | None = None
    top_quintile_excess_ew: float | None = None
    top_quintile_excess_index: float | None = None
    oos_sharpe: float | None = None
    is_sharpe: float | None = None
    dsr: float | None = None
    pbo: float | None = None
    quantile_rho: float | None = None
    turnover_monthly: float | None = None
    max_dd: float | None = None  # negative number
    index_max_dd: float | None = None  # negative number


SIGNAL_GATES = ("nw_t", "mean_ic_21", "icir_monthly")


@dataclass(frozen=True, slots=True)
class GateReport:
    results: dict[str, bool | None]
    tier: Tier
    failed: tuple[str, ...] = field(default_factory=tuple)
    unavailable: tuple[str, ...] = field(default_factory=tuple)


def _ge(x: float | None, thr: float) -> bool | None:
    return None if x is None or math.isnan(x) else bool(x >= thr)


def evaluate_gates(g: GateInputs, cfg: GateConfig | None = None) -> GateReport:
    cfg = cfg or GateConfig()
    t_thr = cfg.min_nw_t_composite if g.is_composite else cfg.min_nw_t_single
    oos_ok: bool | None
    if g.oos_sharpe is None or g.is_sharpe is None:
        oos_ok = None
    else:
        oos_ok = bool(g.oos_sharpe >= cfg.min_oos_to_is_sharpe * g.is_sharpe)
    dd_ok: bool | None
    if g.max_dd is None or g.index_max_dd is None:
        dd_ok = None
    else:
        dd_ok = bool(abs(g.max_dd) <= cfg.max_dd_ratio * abs(g.index_max_dd))
    res: dict[str, bool | None] = {
        "nw_t": _ge(g.nw_t, t_thr),
        "mean_ic_21": _ge(g.mean_ic_21, cfg.min_mean_ic_21),
        "icir_monthly": _ge(g.icir_monthly, cfg.min_icir_monthly),
        "top_quintile_excess_ew": _ge(g.top_quintile_excess_ew, cfg.min_top_quintile_excess_ew),
        "top_quintile_excess_index": _ge(g.top_quintile_excess_index, cfg.min_top_quintile_excess_index),
        "oos_sharpe": oos_ok,
        "dsr": _ge(g.dsr, cfg.min_dsr),
        "pbo": None if g.pbo is None else bool(g.pbo <= cfg.max_pbo),
        "quantile_monotonic": _ge(g.quantile_rho, cfg.min_quantile_rho),
        "turnover": None if g.turnover_monthly is None else bool(g.turnover_monthly <= cfg.max_turnover_monthly),
        "max_drawdown": dd_ok,
    }
    failed = tuple(k for k, v in res.items() if v is False)
    unavailable = tuple(k for k, v in res.items() if v is None)
    if not failed and not unavailable:
        tier = Tier.VERIFIED
    elif all(res[k] is True for k in SIGNAL_GATES):
        tier = Tier.EXPERIMENTAL
    else:
        tier = Tier.DESCRIPTIVE
    return GateReport(res, tier, failed, unavailable)
