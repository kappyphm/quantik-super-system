from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from app.research.model import (
    VN_TZ, FeatureObservation, Forecast, LabeledObservation, MaturedLabel, ModelConfig, fit_model,
)
from app.research.ranking import RankedCandidate, rank_candidates
from app.research.walk_forward import FoldStatus, run_walk_forward


CONFIG = ModelConfig(ridge=1.0, min_train=2, min_calibration=2)


def cutoff(day: int, hour: int = 9) -> datetime:
    return datetime(2026, 11, day, hour, tzinfo=VN_TZ)


def sample(
    instrument: str,
    at: datetime,
    feature: float,
    outcome: float | None,
    *,
    known_at: datetime | None = None,
) -> LabeledObservation:
    observation = FeatureObservation(instrument, at, at, (feature, 2.0))
    completed_at = at + timedelta(hours=1)
    label = MaturedLabel(instrument, at, at + timedelta(minutes=1), completed_at, known_at or completed_at, outcome)
    return LabeledObservation(observation, label)


def training_and_calibration():
    train = [sample("AA", cutoff(2), -1, -0.02), sample("BB", cutoff(2), 1, 0.10)]
    calibration = [sample("AA", cutoff(3), 0, 0.04), sample("BB", cutoff(3), 0, 0.09)]
    return train, calibration


class ModelTests(unittest.TestCase):
    def test_ridge_intercept_and_scale_use_training_and_cost_only_once(self):
        train, calibration = training_and_calibration()
        model = fit_model(train, calibration, as_of=cutoff(4), config=CONFIG)
        self.assertIsNotNone(model)
        self.assertEqual(model.means, (0.0, 2.0))
        self.assertEqual(model.scales, (1.0, 1.0))
        self.assertAlmostEqual(model.intercept, 0.04)
        self.assertAlmostEqual(model.coefficients[0], 0.04)
        self.assertEqual(model.coefficients[1], 0.0)
        observation = FeatureObservation("CC", cutoff(4), cutoff(4), (1.0, 2.0))
        gross = model.predict(observation, as_of=cutoff(4), roundtrip_cost=0.0)
        net = model.predict(observation, as_of=cutoff(4), roundtrip_cost=0.015)
        self.assertAlmostEqual(net.expected_net_return, 0.065)
        self.assertAlmostEqual(gross.lower_net_return - net.lower_net_return, 0.015)
        self.assertAlmostEqual(gross.upper_net_return - net.upper_net_return, 0.015)
        self.assertLess(net.lower_net_return, net.upper_net_return)

    def test_calibration_shock_moves_interval_without_changing_ridge(self):
        train, calibration = training_and_calibration()
        model = fit_model(train, calibration, as_of=cutoff(4), config=CONFIG)
        moved = [sample("AA", cutoff(3), 50, 0.10), sample("BB", cutoff(3), 80, 0.20)]
        changed = fit_model(train, moved, as_of=cutoff(4), config=CONFIG)
        self.assertEqual(model.coefficients, changed.coefficients)
        self.assertEqual(model.means, changed.means)
        self.assertNotEqual(model.lower_residual, changed.lower_residual)

    def test_drops_unavailable_features_unfilled_labels_and_training_overlap(self):
        train, calibration = training_and_calibration()
        train.extend([
            sample("DELAYED", cutoff(2), 25, 0.9, known_at=cutoff(3, 12)),
            sample("NOFILL", cutoff(2), 25, None),
        ])
        late = sample("LATE", cutoff(2), 25, 0.9)
        train.append(replace(late, observation=replace(late.observation, known_at=cutoff(2, 12))))
        model = fit_model(train, calibration, as_of=cutoff(4), config=CONFIG)
        self.assertEqual(model.train_count, 2)
        self.assertEqual(model.calibration_count, 2)
        calibration[1] = sample("BB", cutoff(3), 0, 0.09, known_at=cutoff(4, 12))
        self.assertIsNone(fit_model(train, calibration, as_of=cutoff(4), config=CONFIG))

    def test_rejects_shared_vn_dates_even_if_utc_dates_differ(self):
        train, calibration = training_and_calibration()
        calibration[0] = sample("AA", cutoff(3, 1).astimezone(timezone.utc), 0, 0.04)
        with self.assertRaisesRegex(ValueError, "forecast must start"):
            fit_model(train, calibration, as_of=cutoff(3, 16), config=CONFIG)
        with self.assertRaisesRegex(ValueError, "calibration must start"):
            fit_model([sample("CC", cutoff(3, 0), 0, 0.04)], calibration, as_of=cutoff(4), config=CONFIG)

    def test_rejects_bad_inputs_and_abstains_on_stale_or_unavailable_observation(self):
        train, calibration = training_and_calibration()
        model = fit_model(train, calibration, as_of=cutoff(4), config=CONFIG)
        with self.assertRaisesRegex(ValueError, "timezone"):
            FeatureObservation("AA", cutoff(4).replace(tzinfo=None), cutoff(4), (1.0,))
        with self.assertRaisesRegex(ValueError, "finite"):
            FeatureObservation("AA", cutoff(4), cutoff(4), (float("nan"),))
        with self.assertRaisesRegex(ValueError, "same instrument"):
            LabeledObservation(replace(train[0].observation, instrument_id="OTHER"), train[0].label)
        with self.assertRaisesRegex(ValueError, "label timestamps"):
            MaturedLabel("AA", cutoff(4), cutoff(4), cutoff(5), cutoff(5), 0.1)
        with self.assertRaisesRegex(ValueError, "feature width"):
            model.predict(FeatureObservation("AA", cutoff(4), cutoff(4), (1.0,)), as_of=cutoff(4), roundtrip_cost=0)
        observations = [
            FeatureObservation("AA", cutoff(4), cutoff(4), None),
            FeatureObservation("AA", cutoff(4), cutoff(4, 12), (1.0, 2.0)),
            FeatureObservation("AA", cutoff(3), cutoff(3), (1.0, 2.0)),
        ]
        for observation in observations:
            with self.subTest(observation=observation):
                self.assertIsNone(model.predict(observation, as_of=cutoff(4), roundtrip_cost=0))


class WalkForwardTests(unittest.TestCase):
    def test_shares_training_and_calibration_across_slots_and_does_not_need_test_label(self):
        train, calibration = training_and_calibration()
        calibration.append(sample("DELAYED", cutoff(3), 20, -0.9, known_at=cutoff(4, 12)))
        morning = sample("CC", cutoff(4), 1, -0.9)
        afternoon = LabeledObservation(FeatureObservation("CC", cutoff(4, 16), cutoff(4), (1.0, 2.0)))
        samples = [morning, *calibration, *train, afternoon]
        cutoffs = [cutoff(4, 16), cutoff(4)]
        folds = run_walk_forward(samples, cutoffs, calibration_days=1, roundtrip_cost=0.01, config=CONFIG)
        shuffled = run_walk_forward(
            reversed(samples), reversed(cutoffs), calibration_days=1, roundtrip_cost=0.01, config=CONFIG,
        )
        self.assertEqual(folds, shuffled)
        self.assertEqual(tuple(fold.status for fold in folds), (FoldStatus.READY, FoldStatus.READY))
        self.assertEqual(tuple(fold.calibration_count for fold in folds), (2, 2))
        self.assertEqual(folds[0].forecasts, folds[1].forecasts)
        self.assertAlmostEqual(folds[0].forecasts[0].forecast.expected_net_return, 0.07)

    def test_reports_missing_history_separately_from_missing_current_observation(self):
        train, calibration = training_and_calibration()
        folds = run_walk_forward(
            train + calibration, [cutoff(3), cutoff(4)], calibration_days=1, roundtrip_cost=0.01, config=CONFIG,
        )
        self.assertEqual(folds[0].status, FoldStatus.INSUFFICIENT_HISTORY)
        self.assertEqual(folds[0].observed_count, 2)
        self.assertEqual(folds[1].status, FoldStatus.NO_FORECAST)
        self.assertEqual(folds[1].observed_count, 0)

    def test_afternoon_only_freezes_model_at_opening_cutoff(self):
        train, calibration = training_and_calibration()
        calibration.append(sample("MIDDAY_LABEL", cutoff(3), 0, -0.9, known_at=cutoff(4, 12)))
        afternoon = LabeledObservation(FeatureObservation("CC", cutoff(4, 16), cutoff(4), (1.0, 2.0)))
        samples = train + calibration + [afternoon]
        only_afternoon = run_walk_forward(
            samples, [cutoff(4, 16)], calibration_days=1, roundtrip_cost=0, config=CONFIG,
        )
        both_slots = run_walk_forward(
            samples, [cutoff(4), cutoff(4, 16)], calibration_days=1, roundtrip_cost=0, config=CONFIG,
        )
        self.assertEqual(only_afternoon[0], both_slots[1])
        self.assertEqual(only_afternoon[0].calibration_count, 2)

    def test_rejects_duplicate_instrument_and_cutoff_in_different_timezones(self):
        example = sample("AA", cutoff(2), 5, 0.01).observation
        duplicate = replace(example, cutoff_at=example.cutoff_at.astimezone(timezone.utc))
        with self.assertRaisesRegex(ValueError, "duplicate instrument and cutoff"):
            run_walk_forward(
                [LabeledObservation(example), LabeledObservation(duplicate)],
                [cutoff(3)], calibration_days=1, roundtrip_cost=0,
            )


class RankingTests(unittest.TestCase):
    def test_disjoint_top_five_stable_ties_and_separate_risk(self):
        forecast = Forecast(0.05, -0.02, 0.09)
        candidates = [RankedCandidate(f"GOOD_{i}", forecast, True, 0.1) for i in range(7)]
        candidates += [RankedCandidate(f"AVOID_{i}", forecast, True, 0.9) for i in range(7)]
        candidates += [
            RankedCandidate("UNKNOWN_HOLDER", forecast, True, None),
            RankedCandidate("MISSING_FORECAST", None, True, None),
            RankedCandidate("MISSING_ENTRY", forecast, False, 0.1),
            RankedCandidate("NEGATIVE_UTILITY", Forecast(0.01, -0.03, 0.04), True, 0.1),
        ]
        board = rank_candidates(reversed(candidates))
        self.assertEqual(board, rank_candidates(candidates))
        self.assertEqual([row.instrument_id for row in board.good], [f"GOOD_{i}" for i in range(5)])
        self.assertEqual([row.instrument_id for row in board.avoid], [f"AVOID_{i}" for i in range(5)])

    def test_returns_short_lists_when_entry_and_holder_evidence_differ(self):
        high_holder_risk = RankedCandidate("WARNING", None, False, 0.7)
        board = rank_candidates([high_holder_risk, RankedCandidate("EMPTY", None, False, None)])
        self.assertEqual(board.good, ())
        self.assertEqual(board.avoid, (high_holder_risk,))
        with self.assertRaisesRegex(ValueError, "duplicate instrument"):
            rank_candidates([high_holder_risk, high_holder_risk])
