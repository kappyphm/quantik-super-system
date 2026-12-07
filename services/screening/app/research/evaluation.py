"""Walk-forward evaluation of the quant board against the specification's baselines.

Each cutoff is scored once its labels have matured. The final share of dates is
a holdout reported separately; it is not used to choose anything here.
Unfilled entries earn the cash return (zero), never the security's return.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from math import isfinite, sqrt
from statistics import fmean

from app.research.data import POINT_IN_TIME, Bar, MarketSnapshot
from app.research.factors import FACTOR_SETS, FACTOR_VERSION, build_samples
from app.research.holder_risk import decision_evidence
from app.research.model import RECOMMENDED_MODEL_CONFIG, VN_TZ, ModelConfig
from app.research.ranking import RankingPolicy
from app.research.study import build_research_boards

BASELINES = ("cash", "equal_weight", "momentum")
BOOTSTRAP_MIN_BLOCK_DAYS = 5
BOOTSTRAP_DRAWS = 2000


def _average_ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    if len(x) < 3:
        return None
    rx, ry = _average_ranks(x), _average_ranks(y)
    mx, my = fmean(rx), fmean(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    return sxy / sqrt(sxx * syy) if sxx and syy else None


@dataclass(frozen=True)
class CutoffScore:
    cutoff_at: str
    holdout: bool
    status: str
    forecasts: int
    rank_ic: float | None
    interval_hits: int
    interval_n: int
    good: tuple[str, ...]
    avoid: tuple[str, ...]
    good_return: float | None
    equal_weight_return: float | None
    momentum_return: float | None
    avoid_return: float | None
    universe_return: float | None


@dataclass
class Summary:
    cutoffs: int = 0
    ready: int = 0
    mean_rank_ic: float | None = None
    interval_coverage: float | None = None
    mean_good_return: float | None = None
    mean_excess_vs_equal_weight: float | None = None
    excess_ci_95: tuple[float, float] | None = None
    mean_excess_vs_momentum: float | None = None
    mean_avoid_minus_universe: float | None = None
    abstain_rate: float | None = None


@dataclass
class StudyReport:
    source: str
    listing_coverage: str
    factor_names: tuple[str, ...]
    roundtrip_cost: float
    horizon: int
    development: Summary
    holdout: Summary
    gate_evidence: bool = False
    scores: list[CutoffScore] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _mean(values) -> float | None:
    values = [v for v in values if v is not None and isfinite(v)]
    return fmean(values) if values else None


def block_bootstrap_ci(
    by_day: dict[date, list[float]], *, block_days: int = BOOTSTRAP_MIN_BLOCK_DAYS, seed: int = 7
) -> tuple[float, float] | None:
    """95% interval of the mean daily value, resampling blocks of consecutive
    days so overlapping holding periods stay together."""
    days = sorted(by_day)
    daily = [fmean(by_day[d]) for d in days]
    b = max(block_days, BOOTSTRAP_MIN_BLOCK_DAYS)
    if len(daily) < 2 * b:
        return None
    rng = random.Random(seed)
    n = len(daily)
    means = []
    for _ in range(BOOTSTRAP_DRAWS):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n - b + 1)
            sample.extend(daily[start:start + b])
        means.append(fmean(sample[:n]))
    means.sort()
    return means[int(0.025 * len(means))], means[int(0.975 * len(means)) - 1]


def _summarise(scores: Sequence[CutoffScore], horizon: int) -> Summary:
    if not scores:
        return Summary()
    ready = [s for s in scores if s.status == "READY"]
    excess_by_day: dict[date, list[float]] = defaultdict(list)
    for s in ready:
        if s.equal_weight_return is not None and s.good_return is not None:
            excess_by_day[datetime.fromisoformat(s.cutoff_at).astimezone(VN_TZ).date()].append(
                s.good_return - s.equal_weight_return
            )
    hits = sum(s.interval_hits for s in ready)
    total = sum(s.interval_n for s in ready)
    return Summary(
        cutoffs=len(scores),
        ready=len(ready),
        mean_rank_ic=_mean(s.rank_ic for s in ready),
        interval_coverage=hits / total if total else None,
        mean_good_return=_mean(s.good_return for s in ready),
        mean_excess_vs_equal_weight=_mean(v for vs in excess_by_day.values() for v in vs),
        excess_ci_95=block_bootstrap_ci(excess_by_day, block_days=horizon),
        mean_excess_vs_momentum=_mean(
            s.good_return - s.momentum_return for s in ready
            if s.momentum_return is not None and s.good_return is not None
        ),
        mean_avoid_minus_universe=_mean(
            s.avoid_return - s.universe_return for s in ready
            if s.avoid_return is not None and s.universe_return is not None
        ),
        abstain_rate=sum(1 for s in ready if not s.good) / len(ready) if ready else None,
    )


def run_study(
    snapshot: MarketSnapshot,
    benchmark: Sequence[Bar],
    cutoffs: Sequence[datetime],
    *,
    roundtrip_cost: float,
    horizon: int = 10,
    calibration_days: int = 20,
    holdout_fraction: float = 0.2,
    model_config: ModelConfig = RECOMMENDED_MODEL_CONFIG,
    factor_version: str = FACTOR_VERSION,
    ranking_policy: RankingPolicy = RankingPolicy(),
) -> StudyReport:
    if not 0 <= holdout_fraction < 1:
        raise ValueError("holdout_fraction must be within [0, 1)")
    cutoffs = sorted(cutoffs)
    samples = build_samples(snapshot, benchmark, cutoffs, horizon, version=factor_version)
    by_cutoff: dict[datetime, dict] = defaultdict(dict)
    for s in samples:
        by_cutoff[s.observation.cutoff_at][s.observation.instrument_id] = s
    evidence = [e for c in cutoffs for e in decision_evidence(snapshot, c)]
    eligible = {(e.cutoff_at, e.instrument_id) for e in evidence if e.entry_eligible}
    boards = build_research_boards(
        samples, cutoffs, evidence, calibration_days=calibration_days,
        roundtrip_cost=roundtrip_cost, model_config=model_config, ranking_policy=ranking_policy,
    )
    dates = sorted({c.astimezone(VN_TZ).date() for c in cutoffs})
    first_holdout = dates[int(len(dates) * (1 - holdout_fraction))] if holdout_fraction and dates else None
    # Embargo: development cutoffs whose label window reaches into the holdout are dropped.
    embargo_start = dates[max(0, dates.index(first_holdout) - horizon)] if first_holdout else None
    factor_names = FACTOR_SETS[factor_version]
    momentum_index = factor_names.index("rs_20")

    def realised(cutoff, instrument_id) -> float | None:
        row = by_cutoff[cutoff].get(instrument_id)
        label = row.label if row else None
        if label is None:
            return None
        return 0.0 if label.gross_return is None else label.gross_return - roundtrip_cost

    scores = []
    for research in boards:
        fold, board = research.fold, research.board
        cutoff = fold.cutoff_at
        pairs = [(p.forecast, realised(cutoff, p.instrument_id)) for p in fold.forecasts]
        pairs = [(fc, r) for fc, r in pairs if r is not None]
        universe = [r for i in by_cutoff[cutoff] if (r := realised(cutoff, i)) is not None]
        elig = [r for i in by_cutoff[cutoff] if (cutoff, i) in eligible and (r := realised(cutoff, i)) is not None]
        momentum = sorted(
            (row.observation.values[momentum_index], i) for i, row in by_cutoff[cutoff].items()
            if (cutoff, i) in eligible and row.observation.values is not None
        )[-5:]
        good = [c.instrument_id for c in board.good]
        avoid = [c.instrument_id for c in board.avoid]
        good_r = [realised(cutoff, i) for i in good]
        avoid_r = [r for i in avoid if (r := realised(cutoff, i)) is not None]
        scores.append(CutoffScore(
            cutoff_at=cutoff.isoformat(),
            holdout=first_holdout is not None and cutoff.astimezone(VN_TZ).date() >= first_holdout,
            status=str(fold.status),
            forecasts=len(fold.forecasts),
            rank_ic=spearman([fc.expected_net_return for fc, _ in pairs], [r for _, r in pairs]),
            interval_hits=sum(1 for fc, r in pairs if fc.lower_net_return <= r <= fc.upper_net_return),
            interval_n=len(pairs),
            good=tuple(good),
            avoid=tuple(avoid),
            good_return=(fmean(good_r) if good else 0.0) if all(r is not None for r in good_r) else None,
            equal_weight_return=_mean(elig),
            momentum_return=_mean(realised(cutoff, i) for _, i in momentum),
            avoid_return=_mean(avoid_r),
            universe_return=_mean(universe),
        ))
    dev = [
        s for s in scores
        if not s.holdout and (embargo_start is None or datetime.fromisoformat(s.cutoff_at).astimezone(VN_TZ).date() < embargo_start)
    ]
    hold = [s for s in scores if s.holdout]
    return StudyReport(
        snapshot.source, snapshot.listing_coverage, factor_names, roundtrip_cost, horizon,
        _summarise(dev, horizon), _summarise(hold, horizon),
        gate_evidence=snapshot.listing_coverage == POINT_IN_TIME,
        scores=scores,
    )
