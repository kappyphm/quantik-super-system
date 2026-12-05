"""In-memory replay of target quantities against supplied execution opportunities."""

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_FLOOR
from heapq import heappop, heappush
from typing import Iterable

_ZERO = Decimal(0)


@dataclass(frozen=True)
class Opportunity:
    instrument_id: str
    published_at: datetime
    execution_at: datetime
    target_quantity: int
    lot_size: int
    buy_limit: int
    sell_limit: int
    buy_price: Decimal | None
    sell_price: Decimal | None
    shares_available_at: datetime
    proceeds_available_at: datetime
    buy_fee_rate: Decimal = _ZERO
    sell_fee_rate: Decimal = _ZERO

    def validate(self, reaction_delay: timedelta) -> None:
        for timestamp in (
            self.published_at, self.execution_at, self.shares_available_at,
            self.proceeds_available_at,
        ):
            _require_aware(timestamp)
        if not self.instrument_id:
            raise ValueError("instrument_id is required")
        if not all(type(value) is int and value >= 0 for value in (
            self.target_quantity, self.buy_limit, self.sell_limit,
        )):
            raise ValueError("target and capacity must be nonnegative integers")
        if type(self.lot_size) is not int or self.lot_size <= 0:
            raise ValueError("lot_size must be a positive integer")
        if self.execution_at < self.published_at + reaction_delay:
            raise ValueError("execution precedes the publication plus reaction time")
        if min(self.shares_available_at, self.proceeds_available_at) < self.execution_at:
            raise ValueError("settlement precedes execution")
        for side, price, limit in (
            ("buy", self.buy_price, self.buy_limit),
            ("sell", self.sell_price, self.sell_limit),
        ):
            if price is not None:
                _require_decimal(price, side + " price", positive=True)
            elif limit:
                raise ValueError(f"{side} capacity requires an executable price")
        for fee in (self.buy_fee_rate, self.sell_fee_rate):
            _require_decimal(fee, "fee")
            if fee >= 1:
                raise ValueError("fee rates must be less than one")


@dataclass(frozen=True)
class TargetChange:
    instrument_id: str
    published_at: datetime
    target_quantity: int


@dataclass(frozen=True)
class Mark:
    instrument_id: str
    known_at: datetime
    price: Decimal


@dataclass(frozen=True)
class Attempt:
    instrument_id: str
    published_at: datetime
    execution_at: datetime
    requested_quantity: int
    filled_quantity: int
    status: str


@dataclass(frozen=True)
class PortfolioResult:
    available_cash: Decimal
    unsettled_proceeds: Decimal
    positions: tuple[tuple[str, int], ...]
    attempts: tuple[Attempt, ...]
    net_asset_value: Decimal | None
    unpriced_positions: tuple[str, ...]


@dataclass
class _Book:
    available_cash: Decimal
    receivables: list[tuple[datetime, Decimal]] = field(default_factory=list)
    holdings: dict[str, list[tuple[datetime, int]]] = field(default_factory=dict)

    def settle_cash(self, as_of: datetime) -> None:
        while self.receivables and self.receivables[0][0] <= as_of:
            _, amount = heappop(self.receivables)
            self.available_cash += amount

    def quantity(self, instrument_id: str) -> int:
        return sum(quantity for _, quantity in self.holdings.get(instrument_id, ()))

    def buy(self, order: Opportunity, desired: int) -> int:
        if order.buy_price is None:
            return 0
        cost = order.buy_price * (1 + order.buy_fee_rate)
        affordable = int((self.available_cash / cost).to_integral_value(rounding=ROUND_FLOOR))
        quantity = _round_lots(min(desired, order.buy_limit, affordable), order.lot_size)
        if quantity:
            self.available_cash -= cost * quantity
            self.holdings.setdefault(order.instrument_id, []).append(
                (order.shares_available_at, quantity),
            )
        return quantity

    def sell(self, order: Opportunity, desired: int) -> int:
        if order.sell_price is None:
            return 0
        current = self.holdings[order.instrument_id]
        available = sum(quantity for ready, quantity in current if ready <= order.execution_at)
        quantity = _round_lots(min(desired, order.sell_limit, available), order.lot_size)
        if quantity:
            remaining = quantity
            retained = []
            for ready, held in current:
                if ready <= order.execution_at:
                    used = min(held, remaining)
                    held -= used
                    remaining -= used
                if held:
                    retained.append((ready, held))
            self.holdings[order.instrument_id] = retained
            amount = order.sell_price * quantity * (1 - order.sell_fee_rate)
            heappush(self.receivables, (order.proceeds_available_at, amount))
        return quantity


def _require_aware(timestamp: datetime) -> None:
    if timestamp.utcoffset() is None:
        raise ValueError("replay timestamps must be timezone-aware")


def _require_decimal(amount: Decimal, label: str, *, positive: bool = False) -> None:
    if not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0:
        raise ValueError(f"{label} must be a finite nonnegative Decimal")
    if positive and amount == 0:
        raise ValueError(f"{label} must be positive")


def _round_lots(quantity: int, lot_size: int) -> int:
    return quantity // lot_size * lot_size


def _valuation_marks(marks: Iterable[Mark], as_of: datetime) -> dict[str, Mark]:
    latest: dict[str, Mark] = {}
    seen: dict[tuple[str, datetime], Mark] = {}
    for mark in marks:
        _require_aware(mark.known_at)
        _require_decimal(mark.price, "mark", positive=True)
        if not mark.instrument_id:
            raise ValueError("mark instrument_id is required")
        if mark.known_at > as_of:
            continue
        key = (mark.instrument_id, mark.known_at)
        if seen.setdefault(key, mark) != mark:
            raise ValueError("conflicting valuation marks at the same timestamp")
        previous = latest.get(mark.instrument_id)
        if previous is None or mark.known_at > previous.known_at:
            latest[mark.instrument_id] = mark
    return latest


def _register_target(
    targets: dict[tuple[str, datetime], int], instrument: str, published_at: datetime, quantity: int,
) -> None:
    if targets.setdefault((instrument, published_at), quantity) != quantity:
        raise ValueError("conflicting target quantities at the same publication")


def replay_portfolio(
    opportunities: Iterable[Opportunity],
    marks: Iterable[Mark],
    *,
    initial_cash: Decimal,
    as_of: datetime,
    reaction_delay: timedelta,
    target_changes: Iterable[TargetChange] = (),
) -> PortfolioResult:
    """Apply fills and settle cash in order, using one book across sessions.

    An opportunity provides executable prices and side capacities from a chosen
    execution scenario. A zero capacity with a missing price expresses no fill.
    Orders with the same timestamp use instrument order for shared cash. Later
    publications supersede previous targets when their reaction delay expires.
    A target change may be supplied separately when no opportunity exists yet.
    """
    _require_aware(as_of)
    _require_decimal(initial_cash, "initial_cash")
    if reaction_delay < timedelta(0):
        raise ValueError("reaction_delay must be nonnegative")

    unique: dict[tuple[str, datetime, datetime], Opportunity] = {}
    targets: dict[tuple[str, datetime], int] = {}
    for change in target_changes:
        _require_aware(change.published_at)
        if not change.instrument_id or type(change.target_quantity) is not int or change.target_quantity < 0:
            raise ValueError("target change requires an instrument and a nonnegative integer quantity")
        _register_target(targets, change.instrument_id, change.published_at, change.target_quantity)
    for order in opportunities:
        order.validate(reaction_delay)
        _register_target(targets, order.instrument_id, order.published_at, order.target_quantity)
        order_key = (order.instrument_id, order.published_at, order.execution_at)
        if unique.setdefault(order_key, order) != order:
            raise ValueError("conflicting execution opportunities at the same timestamp")

    publication_times: dict[str, list[datetime]] = {}
    for instrument, published_at in sorted(targets):
        publication_times.setdefault(instrument, []).append(published_at)

    book = _Book(initial_cash)
    attempts = []
    for order in sorted(
        unique.values(),
        key=lambda item: (item.execution_at, item.instrument_id, item.published_at),
    ):
        if order.execution_at > as_of:
            break
        book.settle_cash(order.execution_at)
        requested = order.target_quantity - book.quantity(order.instrument_id)
        times = publication_times[order.instrument_id]
        latest = times[bisect_right(times, order.execution_at - reaction_delay) - 1]
        filled = 0
        if latest != order.published_at:
            status = "SUPERSEDED"
        elif requested == 0:
            status = "AT_TARGET"
        else:
            filled = book.buy(order, requested) if requested > 0 else -book.sell(order, -requested)
            if filled == requested:
                status = "FILLED"
            elif filled:
                status = "PARTIAL_FILL"
            else:
                status = "NO_FILL"
        attempts.append(Attempt(
            order.instrument_id, order.published_at, order.execution_at, requested, filled, status,
        ))

    book.settle_cash(as_of)
    unsettled = sum((amount for _, amount in book.receivables), _ZERO)
    positions = tuple(
        (instrument, quantity)
        for instrument in sorted(book.holdings)
        if (quantity := book.quantity(instrument)) > 0
    )
    latest_marks = _valuation_marks(marks, as_of)
    unpriced = tuple(instrument for instrument, _ in positions if instrument not in latest_marks)
    nav = None
    if not unpriced:
        nav = book.available_cash + unsettled + sum(
            (latest_marks[instrument].price * quantity for instrument, quantity in positions), _ZERO,
        )
    return PortfolioResult(
        book.available_cash, unsettled, positions, tuple(attempts), nav, unpriced,
    )
