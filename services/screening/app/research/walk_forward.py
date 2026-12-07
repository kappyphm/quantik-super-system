"""Offline walk-forward inference grouped by Vietnamese trading date."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum

from .model import VN_TZ, Forecast, LabeledObservation, ModelConfig, fit_model, require_aware, validate_cost


class FoldStatus(StrEnum):
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    NO_FORECAST = "NO_FORECAST"
    READY = "READY"


@dataclass(frozen=True)
class FoldPrediction:
    instrument_id: str
    forecast: Forecast
    contributions: tuple[float, ...] = ()


@dataclass(frozen=True)
class FoldResult:
    cutoff_at: datetime
    status: FoldStatus
    train_count: int | None
    calibration_count: int | None
    observed_count: int
    forecasts: tuple[FoldPrediction, ...]


def run_walk_forward(
    samples: Iterable[LabeledObservation],
    cutoffs: Iterable[datetime],
    *,
    calibration_days: int,
    roundtrip_cost: float,
    config: ModelConfig = ModelConfig(),
) -> tuple[FoldResult, ...]:
    """Freeze the model no later than 09:00 VN and forecast that date's slots.

    Earlier dates with observations define the calibration window. Label
    availability purges training overlap at the calibration boundary and
    calibration overlap at the forecast boundary. The supplied cost is a
    fixed policy input for the experiment, expressed as a return fraction.
    """
    if calibration_days < 1:
        raise ValueError("calibration_days must be positive")
    validate_cost(roundtrip_cost)
    rows_by_cutoff: dict[datetime, dict[str, LabeledObservation]] = defaultdict(dict)
    rows_by_date: dict[date, list[LabeledObservation]] = defaultdict(list)
    for row in samples:
        observation = row.observation
        cutoff = observation.cutoff_at
        if observation.instrument_id in rows_by_cutoff[cutoff]:
            raise ValueError("duplicate instrument and cutoff")
        rows_by_cutoff[cutoff][observation.instrument_id] = row
        rows_by_date[cutoff.astimezone(VN_TZ).date()].append(row)

    cutoffs_by_date: dict[date, set[datetime]] = defaultdict(set)
    for cutoff in cutoffs:
        require_aware(cutoff)
        cutoffs_by_date[cutoff.astimezone(VN_TZ).date()].add(cutoff)

    observed_dates = sorted(rows_by_date)
    folds = []
    for target_date, target_cutoffs in sorted(cutoffs_by_date.items()):
        previous_dates = [day for day in observed_dates if day < target_date]
        training_dates = previous_dates[:-calibration_days]
        validation_dates = previous_dates[-calibration_days:]
        training = [row for day in training_dates for row in rows_by_date[day]]
        validation = [row for day in validation_dates for row in rows_by_date[day]]

        opening_cutoff = datetime.combine(target_date, time(9), tzinfo=VN_TZ)
        earliest_cutoff = min(opening_cutoff, min(target_cutoffs))
        if target_date in rows_by_date:
            earliest_observation = min(row.observation.cutoff_at for row in rows_by_date[target_date])
            earliest_cutoff = min(earliest_cutoff, earliest_observation)
        model = fit_model(training, validation, as_of=earliest_cutoff, config=config)

        for cutoff in sorted(target_cutoffs):
            observations = rows_by_cutoff.get(cutoff, {})
            if model is None:
                folds.append(FoldResult(cutoff, FoldStatus.INSUFFICIENT_HISTORY, None, None, len(observations), ()))
                continue
            forecasts = []
            for instrument_id, row in sorted(observations.items()):
                forecast = model.predict(row.observation, as_of=cutoff, roundtrip_cost=roundtrip_cost)
                if forecast is not None:
                    forecasts.append(FoldPrediction(
                        instrument_id, forecast, model.contributions(row.observation)
                    ))
            status = FoldStatus.READY if forecasts else FoldStatus.NO_FORECAST
            folds.append(FoldResult(
                cutoff, status, model.train_count, model.calibration_count, len(observations), tuple(forecasts)
            ))
    return tuple(folds)
