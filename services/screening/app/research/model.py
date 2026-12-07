"""Point-in-time ridge forecasts with an out-of-training residual interval."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from math import floor, fsum, isfinite, sqrt
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo


VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def require_aware(value: datetime) -> None:
    if value.utcoffset() is None:
        raise ValueError("timestamps must include a timezone")


@dataclass(frozen=True)
class FeatureObservation:
    instrument_id: str
    cutoff_at: datetime
    known_at: datetime
    values: tuple[float, ...] | None

    def __post_init__(self) -> None:
        require_aware(self.cutoff_at)
        require_aware(self.known_at)
        if not self.instrument_id:
            raise ValueError("instrument_id must be nonempty")
        if self.values is not None and (not self.values or not all(map(isfinite, self.values))):
            raise ValueError("feature values must be a nonempty finite vector or None")

    @property
    def available(self) -> bool:
        return self.values is not None and self.known_at <= self.cutoff_at


@dataclass(frozen=True)
class MaturedLabel:
    instrument_id: str
    cutoff_at: datetime
    entry_at: datetime
    completed_at: datetime
    known_at: datetime
    gross_return: float | None

    def __post_init__(self) -> None:
        for timestamp in (self.cutoff_at, self.entry_at, self.completed_at, self.known_at):
            require_aware(timestamp)
        if not self.cutoff_at < self.entry_at <= self.completed_at <= self.known_at:
            raise ValueError("label timestamps must follow cutoff < entry <= completion <= availability")
        if self.gross_return is not None and not isfinite(self.gross_return):
            raise ValueError("gross_return must be finite or None")


@dataclass(frozen=True)
class LabeledObservation:
    observation: FeatureObservation
    label: MaturedLabel | None = None

    def __post_init__(self) -> None:
        if self.label is not None and (
            self.observation.instrument_id != self.label.instrument_id
            or self.observation.cutoff_at != self.label.cutoff_at
        ):
            raise ValueError("label and observation must have the same instrument and cutoff")


@dataclass(frozen=True)
class ModelConfig:
    ridge: float = 1.0
    min_train: int = 30
    min_calibration: int = 20
    lower_probability: float = 0.1
    upper_probability: float = 0.9
    # Weight of a training row halves every ``half_life_days`` VN trading dates
    # back from the latest training date. None weighs all rows equally.
    half_life_days: float | None = None
    # Candidate penalties chosen on the latest ``inner_fraction`` of training
    # dates by mean per-cutoff rank IC, then refit on all training rows. Empty
    # uses ``ridge``.
    ridge_grid: tuple[float, ...] = ()
    inner_fraction: float = 0.2

    def __post_init__(self) -> None:
        if not isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("ridge penalty must be positive and finite")
        if self.half_life_days is not None and (not isfinite(self.half_life_days) or self.half_life_days <= 0):
            raise ValueError("half-life must be positive and finite")
        if any(not isfinite(p) or p <= 0 for p in self.ridge_grid):
            raise ValueError("ridge grid penalties must be positive and finite")
        if not 0 < self.inner_fraction < 1:
            raise ValueError("inner fraction must be within (0, 1)")
        if self.min_train < 2 or self.min_calibration < 2:
            raise ValueError("training and calibration each require at least two observations")
        if not 0 < self.lower_probability < self.upper_probability < 1:
            raise ValueError("quantile probabilities must be strictly ordered within (0, 1)")


# Configuration of the screening board: 60-date half-life, penalty chosen on the
# latest fifth of training dates.
RECOMMENDED_MODEL_CONFIG = ModelConfig(half_life_days=60.0, ridge_grid=(0.3, 1.0, 3.0, 10.0, 30.0, 100.0))


@dataclass(frozen=True)
class Forecast:
    expected_net_return: float
    lower_net_return: float
    upper_net_return: float

    def __post_init__(self) -> None:
        if not all(map(isfinite, (self.expected_net_return, self.lower_net_return, self.upper_net_return))):
            raise ValueError("forecast returns must be finite")
        if self.lower_net_return > self.upper_net_return:
            raise ValueError("forecast interval must be ordered")


@dataclass(frozen=True)
class RidgeModel:
    as_of: datetime
    means: tuple[float, ...]
    scales: tuple[float, ...]
    intercept: float
    coefficients: tuple[float, ...]
    lower_residual: float
    upper_residual: float
    train_count: int
    calibration_count: int
    ridge: float = 1.0

    def predict(
        self, observation: FeatureObservation, *, as_of: datetime, roundtrip_cost: float
    ) -> Forecast | None:
        require_aware(as_of)
        validate_cost(roundtrip_cost)
        values = observation.values
        if as_of != observation.cutoff_at or as_of < self.as_of or not observation.available or values is None:
            return None
        if len(values) != len(self.coefficients):
            raise ValueError("inference feature width differs from the trained model")
        expected_net = _estimate(values, self.means, self.scales, self.intercept, self.coefficients) - roundtrip_cost
        return Forecast(expected_net, expected_net + self.lower_residual, expected_net + self.upper_residual)


def validate_cost(roundtrip_cost: float) -> None:
    if not isfinite(roundtrip_cost) or roundtrip_cost < 0:
        raise ValueError("round-trip cost must be a nonnegative finite return fraction")


def fit_model(
    training: Sequence[LabeledObservation],
    calibration: Sequence[LabeledObservation],
    *,
    as_of: datetime,
    config: ModelConfig = ModelConfig(),
) -> RidgeModel | None:
    """Use earlier VN dates for fitting and later VN dates for calibration."""
    require_aware(as_of)
    if not training or not calibration:
        return None
    train_end = max(row.observation.cutoff_at for row in training)
    calibration_start = min(row.observation.cutoff_at for row in calibration)
    if train_end.astimezone(VN_TZ).date() >= calibration_start.astimezone(VN_TZ).date():
        raise ValueError("calibration must start on a VN date after all training observations")
    calibration_end = max(row.observation.cutoff_at for row in calibration)
    if calibration_end.astimezone(VN_TZ).date() >= as_of.astimezone(VN_TZ).date():
        raise ValueError("forecast must start on a VN date after all calibration observations")

    train = _eligible_rows(training, calibration_start)
    held_out = _eligible_rows(calibration, as_of)
    if len(train) < config.min_train or len(held_out) < config.min_calibration:
        return None

    width = len(train[0][0])
    if any(len(values) != width for values, *_ in train + held_out):
        raise ValueError("training and calibration feature widths must match")
    penalty = _select_penalty(train, config)
    means, scales, intercept, coefficients = _fit(train, penalty, config.half_life_days)
    residuals = sorted(
        actual - _estimate(values, means, scales, intercept, coefficients)
        for values, actual, *_ in held_out
    )
    return RidgeModel(
        as_of=as_of,
        means=means,
        scales=scales,
        intercept=intercept,
        coefficients=coefficients,
        lower_residual=_quantile(residuals, config.lower_probability),
        upper_residual=_quantile(residuals, config.upper_probability),
        train_count=len(train),
        calibration_count=len(held_out),
        ridge=penalty,
    )


Row = tuple[tuple[float, ...], float, datetime, datetime]  # values, outcome, cutoff, label known_at


def _date_weights(rows: Sequence[Row], half_life_days: float | None) -> list[float] | None:
    """Exponential decay by distinct VN trading dates back from the latest, mean 1."""
    if half_life_days is None:
        return None
    dates = sorted({cutoff.astimezone(VN_TZ).date() for _, _, cutoff, _ in rows})
    age = {day: len(dates) - 1 - i for i, day in enumerate(dates)}
    raw = [0.5 ** (age[cutoff.astimezone(VN_TZ).date()] / half_life_days) for _, _, cutoff, _ in rows]
    scale = len(raw) / fsum(raw)
    return [w * scale for w in raw]


Prepared = tuple[tuple[float, ...], tuple[float, ...], float, list[list[float]], list[float]]


def _prepare(rows: Sequence[Row], half_life_days: float | None) -> Prepared:
    """Standardization and the normal equations; independent of the penalty."""
    features = [values for values, *_ in rows]
    outcomes = [outcome for _, outcome, *_ in rows]
    weights = _date_weights(rows, half_life_days)
    columns = tuple(zip(*features, strict=True))
    if weights is None:
        means = tuple(fmean(column) for column in columns)
        scales = tuple(pstdev(column) or 1.0 for column in columns)
        intercept = fmean(outcomes)
    else:
        total = fsum(weights)
        means = tuple(fsum(w * x for w, x in zip(weights, column)) / total for column in columns)
        scales = tuple(
            sqrt(fsum(w * (x - m) ** 2 for w, x in zip(weights, column)) / total) or 1.0
            for column, m in zip(columns, means)
        )
        intercept = fsum(w * y for w, y in zip(weights, outcomes)) / total
    standardized = [_standardize(values, means, scales) for values in features]
    gram, rhs = _normal_equations(standardized, outcomes, intercept, weights)
    return means, scales, intercept, gram, rhs


def _fit(
    rows: Sequence[Row], penalty: float, half_life_days: float | None
) -> tuple[tuple[float, ...], tuple[float, ...], float, tuple[float, ...]]:
    means, scales, intercept, gram, rhs = _prepare(rows, half_life_days)
    return means, scales, intercept, _solve(gram, rhs, penalty)


def _select_penalty(rows: Sequence[Row], config: ModelConfig) -> float:
    """Pick the penalty whose fit on earlier training dates ranks the later
    training dates best. Rows whose label is not known before the inner split
    are dropped from the inner fit (purge)."""
    if len(config.ridge_grid) < 2:
        return config.ridge_grid[0] if config.ridge_grid else config.ridge
    dates = sorted({cutoff.astimezone(VN_TZ).date() for _, _, cutoff, _ in rows})
    split = len(dates) - max(1, round(len(dates) * config.inner_fraction))
    if split < 1:
        return config.ridge
    first_inner = dates[split]
    inner_start = min(c for _, _, c, _ in rows if c.astimezone(VN_TZ).date() == first_inner)
    inner_train = [r for r in rows if r[2].astimezone(VN_TZ).date() < first_inner and r[3] <= inner_start]
    inner_valid = [r for r in rows if r[2].astimezone(VN_TZ).date() >= first_inner]
    if len(inner_train) < config.min_train or len(inner_valid) < config.min_calibration:
        return config.ridge
    best, best_score = config.ridge, None
    means, scales, intercept, gram, rhs = _prepare(inner_train, config.half_life_days)
    for penalty in config.ridge_grid:
        coefficients = _solve(gram, rhs, penalty)
        by_cutoff: dict[datetime, list[tuple[float, float]]] = {}
        for values, actual, cutoff, _ in inner_valid:
            by_cutoff.setdefault(cutoff, []).append(
                (_estimate(values, means, scales, intercept, coefficients), actual)
            )
        ics = [ic for pairs in by_cutoff.values() if (ic := _rank_ic(pairs)) is not None]
        if not ics:
            continue
        score = fmean(ics)
        if best_score is None or score > best_score + 1e-12:
            best, best_score = penalty, score
    return best


def _ranks(values: Sequence[float]) -> list[float]:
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


def _rank_ic(pairs: Sequence[tuple[float, float]]) -> float | None:
    if len(pairs) < 3:
        return None
    x, y = _ranks([p for p, _ in pairs]), _ranks([a for _, a in pairs])
    mx, my = fmean(x), fmean(y)
    sxx = fsum((a - mx) ** 2 for a in x)
    syy = fsum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return fsum((a - mx) * (b - my) for a, b in zip(x, y)) / sqrt(sxx * syy)


def _eligible_rows(rows: Sequence[LabeledObservation], as_of: datetime) -> list[Row]:
    eligible = []
    seen: set[tuple[datetime, str]] = set()
    for row in sorted(rows, key=lambda r: (r.observation.cutoff_at, r.observation.instrument_id)):
        observation = row.observation
        key = (observation.cutoff_at, observation.instrument_id)
        if key in seen:
            raise ValueError("duplicate instrument and cutoff")
        seen.add(key)
        label = row.label
        if (
            observation.available and observation.values is not None
            and label is not None and label.gross_return is not None and label.known_at <= as_of
        ):
            eligible.append((observation.values, label.gross_return, observation.cutoff_at, label.known_at))
    return eligible


def _standardize(values: tuple[float, ...], means: tuple[float, ...], scales: tuple[float, ...]) -> tuple[float, ...]:
    return tuple((value - mean) / scale for value, mean, scale in zip(values, means, scales, strict=True))


def _estimate(
    values: tuple[float, ...], means: tuple[float, ...], scales: tuple[float, ...],
    intercept: float, coefficients: tuple[float, ...],
) -> float:
    standardized = _standardize(values, means, scales)
    return intercept + fsum(value * coefficient for value, coefficient in zip(standardized, coefficients, strict=True))


def _normal_equations(
    features: list[tuple[float, ...]], outcomes: list[float], intercept: float,
    weights: Sequence[float] | None = None,
) -> tuple[list[list[float]], list[float]]:
    """X'WX and X'W(y - intercept) for standardized features."""
    if weights is not None:
        roots = [sqrt(w) for w in weights]
        features = [tuple(r * x for x in row) for r, row in zip(roots, features)]
        centered = [r * (y - intercept) for r, y in zip(roots, outcomes)]
    else:
        centered = [outcome - intercept for outcome in outcomes]
    columns = tuple(zip(*features, strict=True))
    width = len(columns)
    gram = [[0.0] * width for _ in range(width)]
    for i in range(width):
        for j in range(i + 1):
            gram[i][j] = gram[j][i] = fsum(x * y for x, y in zip(columns[i], columns[j], strict=True))
    rhs = [fsum(x * y for x, y in zip(column, centered, strict=True)) for column in columns]
    return gram, rhs


def _solve(gram: list[list[float]], rhs: list[float], penalty: float) -> tuple[float, ...]:
    """(gram + penalty I) b = rhs by Cholesky factorization."""
    width = len(rhs)
    lower = [[0.0] * width for _ in range(width)]
    for i in range(width):
        for j in range(i + 1):
            remainder = gram[i][j] - fsum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = sqrt(remainder + penalty) if i == j else remainder / lower[j][j]
    forward = [0.0] * width
    for i in range(width):
        forward[i] = (rhs[i] - fsum(lower[i][j] * forward[j] for j in range(i))) / lower[i][i]
    solution = [0.0] * width
    for i in reversed(range(width)):
        cross = fsum(lower[j][i] * solution[j] for j in range(i + 1, width))
        solution[i] = (forward[i] - cross) / lower[i][i]
    return tuple(solution)


def _quantile(ordered_values: list[float], probability: float) -> float:
    position = probability * (len(ordered_values) - 1)
    left = floor(position)
    weight = position - left
    right = min(left + 1, len(ordered_values) - 1)
    return (1 - weight) * ordered_values[left] + weight * ordered_values[right]
