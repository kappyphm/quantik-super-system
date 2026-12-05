from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest import TestCase

from app.research.portfolio import Mark, Opportunity, TargetChange, replay_portfolio

_START = datetime(2026, 11, 24, 2, tzinfo=timezone.utc)
_DELAY = timedelta(minutes=5)


def at(hours: int) -> datetime:
    return _START + timedelta(hours=hours)


def order(
    instrument: str,
    published: int,
    executed: int,
    target: int,
    *,
    buy: int = 0,
    sell: int = 0,
    settle: int | None = None,
) -> Opportunity:
    settlement = at(settle if settle is not None else executed)
    return Opportunity(
        instrument, at(published), at(executed), target, 100, buy, sell,
        Decimal("10") if buy else None, Decimal("12") if sell else None,
        settlement, settlement, Decimal(".01"), Decimal(".01"),
    )


def replay(orders, *, hours=100, marks=(), cash="10000", changes=()):
    return replay_portfolio(
        orders, marks, initial_cash=Decimal(cash), as_of=at(hours), reaction_delay=_DELAY,
        target_changes=changes,
    )


class PortfolioTests(TestCase):
    def test_repeated_target_and_duplicate_retry_preserve_one_position(self):
        am = order("A", 0, 1, 400, buy=400, settle=48)
        noon = order("A", 3, 4, 400, buy=400)
        result = replay([noon, am, am], marks=[Mark("A", at(4), Decimal("10"))])
        self.assertEqual([a.status for a in result.attempts], ["FILLED", "AT_TARGET"])
        self.assertEqual(result.positions, (("A", 400),))
        self.assertEqual(result.net_asset_value, Decimal("9960"))

    def test_sell_waits_for_shares_and_cash_reuse_waits_for_settlement(self):
        orders = [
            order("A", 0, 1, 800, buy=800, settle=48),
            order("A", 3, 4, 0, sell=800),
            order("A", 49, 50, 0, sell=800, settle=96),
            order("B", 52, 53, 800, buy=800),
            order("B", 96, 97, 800, buy=800),
        ]
        before = replay(orders, hours=60, marks=[Mark("B", at(60), Decimal("10"))])
        self.assertEqual(before.unsettled_proceeds, Decimal("9504"))
        self.assertEqual(before.available_cash, Decimal("910"))
        self.assertEqual(before.positions, (("B", 100),))
        result = replay(orders, marks=[Mark("B", at(98), Decimal("10"))])
        self.assertEqual([a.filled_quantity for a in result.attempts], [800, 0, -800, 100, 700])
        self.assertEqual(result.positions, (("B", 800),))
        self.assertEqual(result.net_asset_value, Decimal("11344"))

    def test_older_attempt_is_superseded_before_it_can_trade(self):
        older = order("A", 0, 6, 500, buy=500)
        later = order("A", 3, 7, 100, buy=100)
        result = replay([later, older])
        self.assertEqual([a.status for a in result.attempts], ["SUPERSEDED", "FILLED"])
        self.assertEqual(result.positions, (("A", 100),))

    def test_target_withdrawal_cancels_stale_order_without_later_quote(self):
        result = replay(
            [order("A", 0, 6, 500, buy=500)],
            changes=[TargetChange("A", at(3), 0)],
        )
        self.assertEqual(result.attempts[0].status, "SUPERSEDED")
        self.assertEqual(result.positions, ())

    def test_lock_and_future_mark_do_not_remove_inventory_or_produce_nav(self):
        result = replay(
            [order("A", 0, 1, 200, buy=200), order("A", 3, 4, 0)],
            hours=8,
            marks=[Mark("A", at(9), Decimal("7"))],
        )
        self.assertEqual(result.attempts[-1].status, "NO_FILL")
        self.assertEqual(result.positions, (("A", 200),))
        self.assertIsNone(result.net_asset_value)
        self.assertEqual(result.unpriced_positions, ("A",))

    def test_rejects_leaked_fill_or_conflicting_input(self):
        with self.assertRaisesRegex(ValueError, "reaction time"):
            replay([order("A", 1, 1, 100, buy=100)])
        with self.assertRaisesRegex(ValueError, "conflicting target"):
            replay([order("A", 1, 2, 100, buy=100), order("A", 1, 3, 200, buy=100)])
