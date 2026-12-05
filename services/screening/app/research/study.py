"""Offline entry point from point-in-time observations to research boards."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from .model import LabeledObservation, ModelConfig, require_aware
from .ranking import Board, RankedCandidate, RankingPolicy, rank_candidates
from .walk_forward import FoldResult, run_walk_forward


@dataclass(frozen=True)
class DecisionEvidence:
    instrument_id: str
    cutoff_at: datetime
    known_at: datetime
    entry_eligible: bool
    holder_risk: float | None

    def __post_init__(self) -> None:
        require_aware(self.cutoff_at)
        require_aware(self.known_at)
        if not self.instrument_id:
            raise ValueError("evidence requires an instrument")
        if self.holder_risk is not None and not 0 <= self.holder_risk <= 1:
            raise ValueError("holder risk must be within [0, 1]")


@dataclass(frozen=True)
class ResearchBoard:
    fold: FoldResult
    board: Board


def build_research_boards(
    samples: Iterable[LabeledObservation],
    cutoffs: Iterable[datetime],
    evidence: Iterable[DecisionEvidence],
    *,
    calibration_days: int,
    roundtrip_cost: float,
    model_config: ModelConfig = ModelConfig(),
    ranking_policy: RankingPolicy = RankingPolicy(),
) -> tuple[ResearchBoard, ...]:
    """Combine point-in-time forecasts and independent decision evidence.

    Evidence after cutoff cannot affect either list. Valid holder evidence may
    produce a warning even when the entry model abstains.
    """
    evidence_by_cutoff: dict[datetime, dict[str, DecisionEvidence]] = defaultdict(dict)
    for item in evidence:
        if item.known_at <= item.cutoff_at:
            entries = evidence_by_cutoff[item.cutoff_at]
            if entries.setdefault(item.instrument_id, item) != item:
                raise ValueError("conflicting evidence for instrument and cutoff")

    result = []
    for fold in run_walk_forward(
        samples, cutoffs, calibration_days=calibration_days, roundtrip_cost=roundtrip_cost, config=model_config,
    ):
        forecasts = {row.instrument_id: row.forecast for row in fold.forecasts}
        candidates = (
            RankedCandidate(item.instrument_id, forecasts.get(item.instrument_id), item.entry_eligible, item.holder_risk)
            for item in evidence_by_cutoff.get(fold.cutoff_at, {}).values()
        )
        result.append(ResearchBoard(fold, rank_candidates(candidates, policy=ranking_policy)))
    return tuple(result)
