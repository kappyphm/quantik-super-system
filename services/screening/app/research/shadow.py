"""Shadow runs of the quant board. Results are stored for evaluation only; the
public board pointer is never touched (docs/decisions/0012-screening-quant-board.md)."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import session_scope
from app.market_calendar import TradingCalendar, parse_holidays
from app.models import QuantShadowPick, QuantShadowRun
from app.market_rules import normalize_exchange
from app.research.data import MarketDataAdapter, VnstockAdapter, clean_bars, exchange_on, load_snapshot
from app.research.factors import FACTOR_NAMES, FACTOR_VERSION, HORIZON, build_samples
from app.research.holder_risk import RISK_VERSION, decision_evidence
from app.research.model import VN_TZ, ModelConfig
from app.research.ranking import RankingPolicy
from app.research.study import build_research_boards

SLOTS = {"Q09": time(9), "Q12": time(12), "Q16": time(16)}
MIN_EXCHANGE_COVERAGE = 0.9
MAX_FETCH_FAILURE_RATE = 0.10
CALIBRATION_DAYS = 20
HISTORY_CALENDAR_DAYS = 420
MAX_DRIVERS = 3


def top_drivers(contributions: tuple[float, ...], limit: int = MAX_DRIVERS) -> list[dict]:
    """Factors with the largest absolute coefficient x standardised value."""
    if not contributions:
        return []
    named = sorted(zip(FACTOR_NAMES, contributions, strict=True), key=lambda item: (-abs(item[1]), item[0]))
    return [{"factor": name, "contribution": value} for name, value in named[:limit]]


def shadow_params(settings: Settings) -> dict:
    return {
        "factor_version": FACTOR_VERSION,
        "risk_version": RISK_VERSION,
        "horizon": HORIZON,
        "roundtrip_cost": settings.quant_roundtrip_cost,
        "training_days": settings.quant_training_days,
        "calibration_days": CALIBRATION_DAYS,
        "model": ModelConfig().__dict__,
        "ranking": RankingPolicy().__dict__,
    }


def params_hash(params: dict) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _lock(session: Session, cutoff: datetime) -> None:
    if session.get_bind().dialect.name == "postgresql":
        digest = hashlib.sha256(f"quantik-quant-shadow:{cutoff.isoformat()}".encode()).digest()
        key = int.from_bytes(digest[:8], "big", signed=True)
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})


def training_cutoffs(calendar: TradingCalendar, cutoff: datetime, days: int) -> list[datetime]:
    """Daily 16:00 cutoffs on the ``days`` trading days before the cutoff's date."""
    out = []
    day = cutoff.astimezone(VN_TZ).date()
    while len(out) < days:
        day = calendar.previous_trading_day(day)
        out.append(datetime.combine(day, time(16), tzinfo=VN_TZ))
    return sorted(out)


def run_shadow(
    slot: str,
    now: datetime,
    *,
    adapter: MarketDataAdapter | None = None,
    index_rows_fetcher=None,
    settings: Settings | None = None,
    session: Session | None = None,
) -> dict:
    settings = settings or Settings()
    if slot not in SLOTS:
        raise ValueError(f"invalid shadow slot: {slot}")
    if session is None:
        with session_scope(settings) as owned:
            return run_shadow(slot, now, adapter=adapter, index_rows_fetcher=index_rows_fetcher,
                              settings=settings, session=owned)

    calendar = TradingCalendar(parse_holidays(settings.market_holidays))
    cutoff = datetime.combine(now.astimezone(VN_TZ).date(), SLOTS[slot], tzinfo=VN_TZ)
    _lock(session, cutoff)
    done = session.scalars(select(QuantShadowRun).where(
        QuantShadowRun.cutoff_at == cutoff, QuantShadowRun.status == "COMPLETED")).first()
    if done is not None:
        return {"run_id": done.id, "status": done.status, "duplicate": True}

    params = shadow_params(settings)
    run = QuantShadowRun(slot=slot, cutoff_at=cutoff, meta={
        "params": params, "params_hash": params_hash(params),
        "code_version": os.environ.get("QUANTIK_CODE_VERSION", "unknown"),
    })
    session.add(run)
    session.flush()

    if adapter is None:
        from app.provider import VnstockProvider

        provider = VnstockProvider(settings)
        adapter = VnstockAdapter(provider)
        index_rows_fetcher = provider.fetch_index_bars
    start = cutoff.date() - timedelta(days=HISTORY_CALENDAR_DAYS)
    snapshot = load_snapshot(adapter, start=start, end=cutoff.date(), calendar=calendar)
    index_rows = index_rows_fetcher(lookback=HISTORY_CALENDAR_DAYS + 1, end=cutoff.date())
    benchmark, _ = clean_bars("VNINDEX", index_rows, exchange=None, calendar=calendar)

    universe = snapshot.universe(cutoff)
    failure_rate = len(snapshot.failed) / len(universe) if universe else 1.0
    coverage = snapshot.coverage(cutoff)
    meta = dict(run.meta)
    meta.update({
        "source": snapshot.source, "listing_coverage": snapshot.listing_coverage,
        "universe": len(universe), "fetch_failure_rate": failure_rate,
        "exchange_coverage": coverage, "bar_issues": len(snapshot.issues),
    })
    blocked = []
    if not benchmark:
        blocked.append("INDEX_UNAVAILABLE")
    if failure_rate > MAX_FETCH_FAILURE_RATE:
        blocked.append("FETCH_FAILURE_RATE_EXCEEDED")
    if any(v < MIN_EXCHANGE_COVERAGE for k, v in coverage.items() if k != "UNKNOWN"):
        blocked.append("EXCHANGE_COVERAGE_LOW")
    if blocked:
        meta["blocked_reasons"] = blocked
        run.meta, run.status, run.finished_at = meta, "WAITING_DATA", datetime.now(timezone.utc)
        return {"run_id": run.id, "status": run.status, "blocked_reasons": blocked}

    cutoffs = [*training_cutoffs(calendar, cutoff, settings.quant_training_days), cutoff]
    samples = build_samples(snapshot, benchmark, cutoffs)
    evidence = decision_evidence(snapshot, cutoff)
    (research,) = build_research_boards(
        samples, [cutoff], evidence, calibration_days=CALIBRATION_DAYS,
        roundtrip_cost=settings.quant_roundtrip_cost,
    )
    forecasts = {p.instrument_id: p.forecast for p in research.fold.forecasts}
    contributions = {p.instrument_id: p.contributions for p in research.fold.forecasts}
    risks = {e.instrument_id: e.holder_risk for e in evidence}
    cutoff_day = cutoff.date()
    pick_details = {}
    for board, picks in (("GOOD", research.board.good), ("AVOID", research.board.avoid)):
        for rank, pick in enumerate(picks, start=1):
            fc = forecasts.get(pick.instrument_id)
            session.add(QuantShadowPick(
                run_id=run.id, board=board, rank=rank, instrument_id=pick.instrument_id,
                expected_net_return=fc.expected_net_return if fc else None,
                lower_net_return=fc.lower_net_return if fc else None,
                upper_net_return=fc.upper_net_return if fc else None,
                holder_risk=risks.get(pick.instrument_id),
            ))
            pick_details[pick.instrument_id] = {
                "exchange": normalize_exchange(exchange_on(snapshot.listings.get(pick.instrument_id, ()), cutoff_day)),
                "drivers": top_drivers(contributions.get(pick.instrument_id, ())) if fc else [],
            }
    watermark = max(
        (bars[-1].session for i in universe if (bars := snapshot.bars_as_of(i, cutoff))), default=None
    )
    meta.update({
        "fold_status": str(research.fold.status), "train_count": research.fold.train_count,
        "calibration_count": research.fold.calibration_count, "forecasts": len(forecasts),
        "good": [p.instrument_id for p in research.board.good],
        "avoid": [p.instrument_id for p in research.board.avoid],
        "pick_details": pick_details,
        "data_watermark": watermark.isoformat() if watermark else None,
    })
    run.meta, run.status, run.finished_at = meta, "COMPLETED", datetime.now(timezone.utc)
    return {"run_id": run.id, "status": run.status, "good": meta["good"], "avoid": meta["avoid"]}
