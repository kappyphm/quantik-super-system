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

    def __post_init__(self) -> None:
        if not isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("ridge penalty must be positive and finite")
        if self.min_train < 2 or self.min_calibration < 2:
            raise ValueError("training and calibration each require at least two observations")
        if not 0 < self.lower_probability < self.upper_probability < 1:
            raise ValueError("quantile probabilities must be strictly ordered within (0, 1)")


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

    def contributions(self, observation: FeatureObservation) -> tuple[float, ...]:
        """Coefficient times standardised value per factor, in return units."""
        values = observation.values
        if values is None:
            return ()
        if len(values) != len(self.coefficients):
            raise ValueError("inference feature width differs from the trained model")
        standardized = _standardize(values, self.means, self.scales)
        return tuple(value * coefficient for value, coefficient in zip(standardized, self.coefficients, strict=True))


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

    features = [values for values, _ in train]
    outcomes = [outcome for _, outcome in train]
    width = len(features[0])
    if any(len(values) != width for values, _ in train + held_out):
        raise ValueError("training and calibration feature widths must match")
    columns = tuple(zip(*features, strict=True))
    means = tuple(fmean(column) for column in columns)
    scales = tuple(pstdev(column) or 1.0 for column in columns)
    standardized = [_standardize(values, means, scales) for values in features]
    intercept = fmean(outcomes)
    coefficients = _fit_coefficients(standardized, outcomes, intercept, config.ridge)
    residuals = sorted(
        actual - _estimate(values, means, scales, intercept, coefficients)
        for values, actual in held_out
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
    )


def _eligible_rows(
    rows: Sequence[LabeledObservation], as_of: datetime
) -> list[tuple[tuple[float, ...], float]]:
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
            eligible.append((observation.values, label.gross_return))
    return eligible


def _standardize(values: tuple[float, ...], means: tuple[float, ...], scales: tuple[float, ...]) -> tuple[float, ...]:
    return tuple((value - mean) / scale for value, mean, scale in zip(values, means, scales, strict=True))


def _estimate(
    values: tuple[float, ...], means: tuple[float, ...], scales: tuple[float, ...],
    intercept: float, coefficients: tuple[float, ...],
) -> float:
    standardized = _standardize(values, means, scales)
    return intercept + fsum(value * coefficient for value, coefficient in zip(standardized, coefficients, strict=True))


def _fit_coefficients(
    features: list[tuple[float, ...]], outcomes: list[float], intercept: float, penalty: float
) -> tuple[float, ...]:
    """Solve the regularized least-squares system by Cholesky factorization."""
    columns = tuple(zip(*features, strict=True))
    centered = [outcome - intercept for outcome in outcomes]
    width = len(columns)
    lower = [[0.0] * width for _ in columns]
    for i, left in enumerate(columns):
        for j in range(i + 1):
            right = columns[j]
            gram = fsum(x * y for x, y in zip(left, right, strict=True))
            remainder = gram - fsum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = sqrt(remainder + penalty) if i == j else remainder / lower[j][j]

    forward = [0.0] * width
    for i, column in enumerate(columns):
        target = fsum(x * y for x, y in zip(column, centered, strict=True))
        forward[i] = (target - fsum(lower[i][j] * forward[j] for j in range(i))) / lower[i][i]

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
