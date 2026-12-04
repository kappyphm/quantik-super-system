"""Frozen Vietnamese market microstructure constants.

Every constant below carries its source and the marker ``unverified``: the
source is a design document (methodology-spec.md, analysis-engine-principles.md)
and has NOT been checked against the original regulation text. All other modules
must import these values from here instead of redefining them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Exchange(StrEnum):
    HOSE = "HOSE"
    HNX = "HNX"
    UPCOM = "UPCOM"


@dataclass(frozen=True, slots=True)
class MarketRules:
    """Immutable market configuration (prices are in VND)."""

    # Daily price limits. Source: methodology-spec.md §0 and
    # analysis-engine-principles.md §9 (VNMarketRules). unverified.
    limit_hose: float = 0.07
    limit_hnx: float = 0.10
    limit_upcom: float = 0.15

    # Tick size. Source: analysis-engine-principles.md §9 (HOSE <10k: 10,
    # <50k: 50, else 100; HNX/UPCOM 100). unverified.
    hose_tick_band_1_max: float = 10_000.0
    hose_tick_band_2_max: float = 50_000.0
    hose_tick_1: float = 10.0
    hose_tick_2: float = 50.0
    hose_tick_3: float = 100.0
    other_tick: float = 100.0

    # Board lot. Source: methodology-spec.md §0 (HOSE lot 100). unverified.
    lot_size: int = 100

    # Sell tax 0.1% and broker fee 0.15% per side. Source: methodology-spec.md
    # §0 (fee varies 0.1-0.3%) and equity-factor-backtest.md §3. unverified.
    sell_tax: float = 0.001
    fee_per_side: float = 0.0015

    # Settlement T+2: minimum holding sessions. Source: methodology-spec.md §0,
    # analysis-engine-principles.md §9. unverified.
    settlement_sessions: int = 2

    # Lock-day detection tolerance: close == high and r >= limit - 0.1%.
    # Source: methodology-spec.md §0 (|r| >= limit-0.1%). unverified.
    lock_tolerance: float = 0.001

    # Data-error margin added above the highest limit: |r| > 0.15 + margin is
    # treated as a data error. Source: equity-factor-backtest.md §2
    # (15.75% threshold). unverified.
    error_margin: float = 0.0075

    # Slippage per side by ADV20 value tier (VND): (min_adv, slippage).
    # Source: methodology-spec.md §0 (0.1% >50bn, 0.3% 10-50bn, 0.6% 3-10bn);
    # the <3bn tier (1.0%) is an additional assumption. unverified.
    slippage_tiers: tuple[tuple[float, float], ...] = (
        (50e9, 0.001),
        (10e9, 0.003),
        (3e9, 0.006),
        (0.0, 0.010),
    )

    def limit(self, exchange: Exchange | str) -> float:
        ex = Exchange(exchange)
        return {
            Exchange.HOSE: self.limit_hose,
            Exchange.HNX: self.limit_hnx,
            Exchange.UPCOM: self.limit_upcom,
        }[ex]

    @property
    def max_limit(self) -> float:
        return max(self.limit_hose, self.limit_hnx, self.limit_upcom)

    @property
    def error_threshold(self) -> float:
        return self.max_limit + self.error_margin

    def tick(self, exchange: Exchange | str, price: float) -> float:
        if Exchange(exchange) is not Exchange.HOSE:
            return self.other_tick
        if price < self.hose_tick_band_1_max:
            return self.hose_tick_1
        if price < self.hose_tick_band_2_max:
            return self.hose_tick_2
        return self.hose_tick_3

    def slippage(self, adv_value: float) -> float:
        """Per-side slippage for an ADV20 value (NaN or <=0 gets the worst tier)."""
        if not adv_value > 0:
            return self.slippage_tiers[-1][1]
        for floor, slip in self.slippage_tiers:
            if adv_value >= floor:
                return slip
        return self.slippage_tiers[-1][1]

    def round_trip_cost(self, adv_value: float) -> float:
        return 2 * self.fee_per_side + self.sell_tax + 2 * self.slippage(adv_value)


DEFAULT_RULES = MarketRules()
