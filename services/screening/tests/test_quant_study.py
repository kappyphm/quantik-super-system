from datetime import datetime, timedelta
from decimal import Decimal
from unittest import TestCase
from zoneinfo import ZoneInfo

from app.research.model import FeatureObservation, LabeledObservation, MaturedLabel, ModelConfig
from app.research.portfolio import Mark, Opportunity, replay_portfolio
from app.research.study import DecisionEvidence, build_research_boards
from app.research.walk_forward import FoldStatus

_VN = ZoneInfo("Asia/Ho_Chi_Minh")
_STEP = timedelta(minutes=5)


def cutoff(day: int, hour: int = 9) -> datetime:
    return datetime(2026, 11, day, hour, tzinfo=_VN)


def sample(instrument: str, time: datetime, value: float, outcome: float | None = None):
    label = None
    if outcome is not None:
        label = MaturedLabel(
            instrument, time, time + _STEP, time + 2 * _STEP, time + 3 * _STEP, outcome,
        )
    return LabeledObservation(FeatureObservation(instrument, time, time, (value,)), label)


class ResearchStudyTests(TestCase):
    def test_offline_forecasts_board_and_shared_portfolio(self):
        slots = [cutoff(26), cutoff(26, 12)]
        rows = [
            sample(symbol, cutoff(day), factor, 0.03)
            for day in (24, 25)
            for symbol, factor in (("A", 1.0), ("B", 2.0))
        ]
        rows += [sample(symbol, slot, 1.0) for slot in slots for symbol in ("A", "B", "C")]
        evidence = [
            row
            for slot in slots
            for row in (
                DecisionEvidence("A", slot, slot, True, 0.1),
                DecisionEvidence("B", slot, slot, False, 0.9),
                DecisionEvidence("C", slot, slot + _STEP, True, 0.2),
            )
        ]
        outputs = build_research_boards(
            rows, reversed(slots), evidence, calibration_days=1, roundtrip_cost=0.01,
            model_config=ModelConfig(min_train=2, min_calibration=2),
        )
        for result in outputs:
            self.assertEqual(result.fold.status, FoldStatus.READY)
            self.assertEqual([item.instrument_id for item in result.board.good], ["A"])
            self.assertEqual([item.instrument_id for item in result.board.avoid], ["B"])

        opportunities = [
            Opportunity(
                result.board.good[0].instrument_id, result.fold.cutoff_at, result.fold.cutoff_at + _STEP,
                100, 100, 100, 0, Decimal("10"), None, cutoff(30), cutoff(30),
            )
            for result in outputs
        ]
        book = replay_portfolio(
            opportunities, [Mark("A", cutoff(26, 16), Decimal("10"))],
            initial_cash=Decimal("5000"), as_of=cutoff(26, 16), reaction_delay=_STEP,
        )
        self.assertEqual([fill.status for fill in book.attempts], ["FILLED", "AT_TARGET"])
        self.assertEqual(book.positions, (("A", 100),))
        self.assertEqual(book.net_asset_value, Decimal("5000"))
