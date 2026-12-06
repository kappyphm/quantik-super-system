"""Holder risk: how often holding this instrument went badly in its own recent past.

For each past start session whose whole holding window was already known at the
cutoff, an event is a drawdown from the start close beyond ``LOSS_THRESHOLD`` or
a session locked at the floor (the holder could not sell). The score is the
share of windows with an event. It is an empirical frequency in [0, 1]; whether
it reads as a probability is measured out of sample in the walk-forward study.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.market_rules import CEILING_LOCK_FRACTION, PRICE_LIMITS, normalize_exchange
from app.research.data import Bar, MarketSnapshot, exchange_on
from app.research.factors import entry_eligible
from app.research.model import VN_TZ, require_aware
from app.research.study import DecisionEvidence

HOLD_SESSIONS = 10
LOSS_THRESHOLD = 0.10
LOOKBACK_SESSIONS = 250
MIN_WINDOWS = 60
RISK_VERSION = "holder-freq-v1"


def floor_locked(bar: Bar, prev_close: float, limit: float | None) -> bool:
    return limit is not None and bar.low >= bar.high and bar.close / prev_close - 1 <= -CEILING_LOCK_FRACTION * limit


def holder_risk(bars: Sequence[Bar], limit: float | None) -> float | None:
    """Event share over every complete window in the last ``LOOKBACK_SESSIONS``
    known bars; None with fewer than ``MIN_WINDOWS`` windows."""
    bars = list(bars)[-(LOOKBACK_SESSIONS + 1):]
    locked = [False] + [floor_locked(bars[i], bars[i - 1].close, limit) for i in range(1, len(bars))]
    windows = events = 0
    for start in range(len(bars) - HOLD_SESSIONS):
        window = range(start + 1, start + HOLD_SESSIONS + 1)
        base = bars[start].close
        drawdown = min(bars[i].close for i in window) / base - 1
        windows += 1
        events += int(drawdown <= -LOSS_THRESHOLD or any(locked[i] for i in window))
    if windows < MIN_WINDOWS:
        return None
    return events / windows


def decision_evidence(snapshot: MarketSnapshot, cutoff: datetime) -> list[DecisionEvidence]:
    """Entry eligibility and holder risk for every listed instrument, both from
    bars known at the cutoff."""
    require_aware(cutoff)
    out = []
    day = cutoff.astimezone(VN_TZ).date()
    for instrument_id in snapshot.universe(cutoff):
        bars = snapshot.bars_as_of(instrument_id, cutoff)
        if not bars:
            continue
        exchange = normalize_exchange(exchange_on(snapshot.listings[instrument_id], day))
        risk = holder_risk(bars, PRICE_LIMITS.get(exchange or ""))
        out.append(DecisionEvidence(
            instrument_id, cutoff, bars[-1].known_at, entry_eligible(instrument_id, snapshot, cutoff), risk
        ))
    return out
