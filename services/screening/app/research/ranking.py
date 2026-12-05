"""Build two disjoint Screening lists using entry and holder evidence."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite

from .model import Forecast


@dataclass(frozen=True)
class RankedCandidate:
    instrument_id: str
    forecast: Forecast | None
    entry_eligible: bool
    holder_risk: float | None

    def __post_init__(self) -> None:
        if not self.instrument_id:
            raise ValueError("instrument_id must be nonempty")
        if self.holder_risk is not None and not 0 <= self.holder_risk <= 1:
            raise ValueError("holder risk must be a score within [0, 1] or None")


@dataclass(frozen=True)
class RankingPolicy:
    min_net_return: float = 0.0
    min_lower_net_return: float = -0.05
    avoid_at_holder_risk: float = 0.5
    downside_weight: float = 1.0

    def __post_init__(self) -> None:
        if not isfinite(self.min_net_return) or self.min_net_return < 0:
            raise ValueError("minimum net return must be nonnegative and finite")
        if not isfinite(self.min_lower_net_return):
            raise ValueError("minimum lower net return must be finite")
        if not 0 < self.avoid_at_holder_risk <= 1:
            raise ValueError("avoid threshold must be within (0, 1]")
        if not isfinite(self.downside_weight) or self.downside_weight < 0:
            raise ValueError("downside weight must be nonnegative and finite")


@dataclass(frozen=True)
class Board:
    good: tuple[RankedCandidate, ...]
    avoid: tuple[RankedCandidate, ...]


def rank_candidates(candidates: Iterable[RankedCandidate], *, policy: RankingPolicy = RankingPolicy()) -> Board:
    """Rank eligible entries by net utility and warnings by independent holder risk.

    The caller supplies holder risk already available at the decision cutoff.
    Missing entry evidence never becomes a holder warning by itself.
    """
    seen: set[str] = set()
    good: list[tuple[float, RankedCandidate]] = []
    avoid: list[tuple[float, RankedCandidate]] = []
    for candidate in candidates:
        if candidate.instrument_id in seen:
            raise ValueError("duplicate instrument in ranking input")
        seen.add(candidate.instrument_id)
        risk = candidate.holder_risk
        if risk is None:
            continue
        if risk >= policy.avoid_at_holder_risk:
            avoid.append((risk, candidate))
            continue

        forecast = candidate.forecast
        if not candidate.entry_eligible or forecast is None:
            continue
        utility = forecast.expected_net_return + policy.downside_weight * min(0.0, forecast.lower_net_return)
        if (
            forecast.expected_net_return > policy.min_net_return
            and forecast.lower_net_return >= policy.min_lower_net_return
            and utility > 0
        ):
            good.append((utility, candidate))

    good.sort(key=lambda item: (-item[0], item[1].instrument_id))
    avoid.sort(key=lambda item: (-item[0], item[1].instrument_id))
    return Board(tuple(candidate for _, candidate in good[:5]), tuple(candidate for _, candidate in avoid[:5]))
