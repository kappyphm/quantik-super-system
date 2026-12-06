"""Screening run pipeline.

Fetch universe -> fetch bars per symbol + VNINDEX (in-memory only) -> score ->
rank (overall + distribution, top_n) -> publish atomically to own Postgres.
Only scoring results are persisted; raw prices never touch the DB.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.market_calendar import TradingCalendar, parse_holidays
from app.db import session_scope
from app.models import PublishedScreening, ScreeningResult, ScreeningRun
from app.provider import RetryableProviderError, VnstockProvider
from app import scoring
from app.scoring import rank_results, score_symbol

logger = logging.getLogger(__name__)

VALID_SLOTS = ("AM", "PM", "ALL")

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_MARKET_CLOSE = time(15, 0)

# A run publishes only when its data is representative of the whole market.
DATA_SESSION_COVERAGE = 0.80
MAX_FETCH_FAILURE_RATE = 0.10
# RUNNING rows older than this belong to a process that died mid-run.
ORPHAN_RUN_AFTER = timedelta(hours=2)

UNIVERSE_REQUEST = "request"
UNIVERSE_PROVIDER = "provider"
UNIVERSE_SETTINGS_FALLBACK = "settings_fallback"


def calendar_for(settings: Settings | None = None) -> TradingCalendar:
    settings = settings or Settings()
    return TradingCalendar(parse_holidays(settings.market_holidays))


def expected_session_for(now: datetime, slot: str, calendar: TradingCalendar | None = None) -> str:
    """Most recent trading session whose data should exist at `now`.

    AM runs mid-session, so the expected session is the previous trading day.
    PM/ALL expect today once the market has closed, otherwise the previous day.
    """
    calendar = calendar or TradingCalendar()
    local = now.astimezone(VN_TZ) if now.tzinfo else now.replace(tzinfo=VN_TZ)
    today = local.date()
    if slot != "AM" and calendar.is_trading_day(today) and local.time() >= _MARKET_CLOSE:
        return today.isoformat()
    return calendar.previous_trading_day(today).isoformat()


def count_stale_sessions(
    data_session: str | None,
    expected_session: str | None,
    calendar: TradingCalendar | None = None,
) -> int:
    """Trading sessions in (data_session, expected_session]."""
    if not data_session or not expected_session or data_session >= expected_session:
        return 0
    calendar = calendar or TradingCalendar()
    return calendar.sessions_between(date.fromisoformat(data_session), date.fromisoformat(expected_session))


def representative_session(last_dates: list[str], coverage: float = DATA_SESSION_COVERAGE) -> str | None:
    """Latest session that at least `coverage` of the symbols have reached.

    A single symbol with fresher data must not make the whole run look fresh.
    """
    if not last_dates:
        return None
    ordered = sorted(last_dates, reverse=True)
    needed = max(1, math.ceil(coverage * len(ordered) - 1e-9))
    return ordered[needed - 1]


def truncate_to_session(bars: list[dict[str, Any]] | None, target_session: str | None) -> list[dict[str, Any]] | None:
    """Drop bars dated after the target session (e.g. an in-progress session)."""
    if not bars or not target_session:
        return bars
    return [bar for bar in bars if str(bar.get("date", ""))[:10] <= target_session]


def params_hash(top_n: int, settings: Settings) -> str:
    params = {
        "rules": scoring.RULES,
        "min_traded_value_20_vnd": scoring.MIN_TRADED_VALUE_20_VND,
        "price_limits": scoring.PRICE_LIMITS,
        "ceiling_lock_fraction": scoring.CEILING_LOCK_FRACTION,
        "market_holidays": settings.market_holidays,
        "top_n": top_n,
        "max_stale_sessions": settings.max_stale_sessions,
        "data_session_coverage": DATA_SESSION_COVERAGE,
        "max_fetch_failure_rate": MAX_FETCH_FAILURE_RATE,
    }
    encoded = json.dumps(params, sort_keys=True, default=list).encode()
    return hashlib.sha256(encoded).hexdigest()[:16]


def _code_version() -> str:
    return os.environ.get("QUANTIK_CODE_VERSION", "unknown")


def _resolve_universe(symbols: list[str] | None, provider, settings: Settings) -> tuple[list[str], str]:
    if symbols:
        return [s.strip().upper() for s in symbols if s and s.strip()], UNIVERSE_REQUEST
    try:
        universe = provider.fetch_universe()
        if universe:
            return [s.strip().upper() for s in universe if s and s.strip()], UNIVERSE_PROVIDER
    except Exception as exc:  # provider down -> configured smoke list, never published
        logger.warning("universe fetch failed (%s); falling back to settings.screening_symbols", exc)
    fallback = [s.strip().upper() for s in settings.screening_symbols.split(",") if s.strip()]
    if fallback:
        return fallback, UNIVERSE_SETTINGS_FALLBACK
    raise RetryableProviderError("UNIVERSE_UNAVAILABLE", "no symbols from provider or settings")


def _advisory_key(slot: str, target_session: str | None) -> int:
    """64-bit advisory lock key for (slot, target_session).

    SHA-256 truncated to a signed 64-bit int (Postgres bigint range).
    A 32-bit crc32 key can collide across distinct slot/session pairs.
    """
    digest = hashlib.sha256(f"quantik-screening:{slot}:{target_session}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _lock_slot_session(session: Session, slot: str, target_session: str | None) -> None:
    """Serialize concurrent runs for the same slot and target session (Postgres only)."""
    if session.get_bind().dialect.name != "postgresql":
        return
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": _advisory_key(slot, target_session)},
    )


def _published_for(session: Session, slot: str, target_session: str | None) -> ScreeningRun | None:
    if not target_session:
        return None
    stmt = (
        select(ScreeningRun)
        .where(
            ScreeningRun.slot == slot,
            ScreeningRun.target_session == target_session,
            ScreeningRun.status == "PUBLISHED",
        )
        .order_by(ScreeningRun.published_at.desc())
        .limit(1)
    )
    return session.execute(stmt).scalars().first()


def sweep_orphaned_runs(session: Session, now: datetime | None = None) -> int:
    """Mark RUNNING rows left by a crashed process as FAILED."""
    cutoff = (now or datetime.now(timezone.utc)) - ORPHAN_RUN_AFTER
    stale = session.execute(
        select(ScreeningRun).where(ScreeningRun.status == "RUNNING", ScreeningRun.created_at < cutoff)
    ).scalars().all()
    for run in stale:
        run.status = "FAILED"
        run.error = "ORPHANED_RUN"
    return len(stale)


def _pointer_would_regress(session: Session, publish_slot: str, target_session: str | None) -> bool:
    """True when the slot already points at a run for a later target session."""
    published = session.get(PublishedScreening, publish_slot)
    if published is None or not target_session:
        return False
    current = session.get(ScreeningRun, published.run_id)
    return bool(current and current.target_session and current.target_session > target_session)


def _result_payload(scored: dict[str, Any]) -> dict[str, Any]:
    features = scored.get("features") or {}
    return {
        "groups": scored["groups"],
        "criteria": scored["criteria"],
        "features": features,
        "price_summary": {
            "close": features.get("close"),
            "ma20": features.get("ma20"),
            "ma50": features.get("ma50"),
            "high20": features.get("high20"),
            "low20": features.get("low20"),
            "high52": features.get("high52"),
            "pct_of_high20": features.get("pct_of_high20"),
            "pct_change_1d": features.get("pct_change_1d"),
            "pct_change_10d": features.get("pct_change_10d"),
            "pct_change_20d": features.get("pct_change_20d"),
        },
        "volume_context": {
            "vol_avg5": features.get("vol_avg5"),
            "vol_avg20": features.get("vol_avg20"),
            "vol_ratio_20": features.get("vol_ratio_20"),
        },
        "rejection_reasons": scored.get("rejection_reasons", []),
        "rank_overall_tied": scored.get("rank_overall_tied", False),
        "exchange": scored.get("exchange"),
        "ceiling_locked": scored.get("ceiling_locked"),
        "rank_distribution_tied": scored.get("rank_distribution_tied", False),
    }


def run_screening(
    slot: str = "ALL",
    symbols: list[str] | None = None,
    provider=None,
    settings: Settings | None = None,
    top_n: int | None = None,
    session: Session | None = None,
    now: datetime | None = None,
    expected_session: str | None = None,
) -> dict[str, Any]:
    """Run one screening synchronously. Returns a run summary dict.

    Pass `session` to run inside a caller-managed transaction (tests);
    otherwise the run is split into short transactions so the provider
    fetch (which can take tens of minutes for the whole market) never
    holds a DB transaction, connection, or advisory lock:
      1. short txn: lock, sweep orphans, duplicate check, create RUNNING row
      2. fetch + score outside any transaction
      3. short txn: lock, re-check duplicate, persist results + publish
    Publishing stays atomic: results and the published_screenings pointer
    commit together in phase 3.
    """
    settings = settings or Settings()
    slot = (slot or "ALL").upper()
    if slot not in VALID_SLOTS:
        raise ValueError(f"invalid slot: {slot}")
    top_n = top_n if top_n is not None else settings.top_n
    provider = provider or VnstockProvider(settings)

    if expected_session is None and now is not None:
        expected_session = expected_session_for(now, slot, calendar_for(settings))

    if session is not None:
        return _run(slot, symbols, provider, settings, top_n, session, expected_session)
    return _run_owned(slot, symbols, provider, settings, top_n, expected_session)


def _duplicate_summary(existing: ScreeningRun) -> dict[str, Any]:
    meta = existing.meta or {}
    return {
        "run_id": existing.id,
        "slot": existing.slot,
        "status": existing.status,
        "duplicate_of_published": True,
        "data_session": existing.data_session,
        "expected_session": existing.target_session,
        "stale_sessions": meta.get("stale_sessions", 0),
        "stale_reasons": meta.get("stale_reasons", []),
        "publish_blocked_reasons": [],
        "symbol_count": existing.symbol_count,
        "eligible_count": existing.eligible_count,
        "failures": meta.get("failures", {}),
    }


def _begin_run(session: Session, slot: str, target_session: str | None) -> tuple[str | None, dict | None]:
    """Phase 1 (short txn): lock, sweep, duplicate check, create RUNNING row.

    Returns (run_id, None) to proceed, or (None, duplicate_summary).
    Caller commits.
    """
    _lock_slot_session(session, slot, target_session)
    sweep_orphaned_runs(session)
    existing = _published_for(session, slot, target_session)
    if existing is not None:
        return None, _duplicate_summary(existing)
    run = ScreeningRun(slot=slot, status="RUNNING")
    session.add(run)
    session.flush()
    return run.id, None


def _fetch_and_score(symbols, provider, settings, target_session) -> dict[str, Any]:
    """Phase 2: provider fetch + scoring. No DB access at all."""
    end = date.fromisoformat(target_session) if target_session else None
    universe, universe_source = _resolve_universe(symbols, provider, settings)
    exchanges = provider.exchanges() if hasattr(provider, "exchanges") else {}
    try:
        index_bars = truncate_to_session(provider.fetch_index_bars(end=end), target_session)
    except Exception as exc:
        logger.warning("VNINDEX fetch failed (%s); RS criteria will be UNAVAILABLE", exc)
        index_bars = None

    scored_all: list[dict[str, Any]] = []
    failures: dict[str, str] = {}
    last_dates: list[str] = []
    for symbol in universe:
        try:
            bars = truncate_to_session(provider.fetch_bars(symbol, end=end), target_session)
        except RetryableProviderError as exc:
            failures[symbol] = exc.code
            continue
        except Exception as exc:  # defensive: one bad symbol must not kill the run
            failures[symbol] = f"FETCH_ERROR:{type(exc).__name__}"
            continue
        if bars:
            last_dates.append(str(bars[-1].get("date", ""))[:10])
        try:
            scored_all.append(score_symbol(symbol, bars, index_bars, exchanges.get(symbol)))
        except Exception as exc:  # one bad symbol must not kill the run
            logger.warning("scoring failed for %s (%s)", symbol, exc)
            failures[symbol] = f"SCORE_ERROR:{type(exc).__name__}"
            continue
    return {
        "universe": universe,
        "universe_source": universe_source,
        "index_bars": index_bars,
        "scored_all": scored_all,
        "failures": failures,
        "last_dates": last_dates,
        "exchanges": exchanges,
    }


def _persist_run(session: Session, run_id: str, slot: str, target_session, fetched: dict, settings, top_n) -> dict[str, Any]:
    """Phase 3 (short txn): gates, persist results, publish atomically."""
    universe = fetched["universe"]
    universe_source = fetched["universe_source"]
    index_bars = fetched["index_bars"]
    scored_all = fetched["scored_all"]
    failures = fetched["failures"]
    last_dates = fetched["last_dates"]

    run = session.get(ScreeningRun, run_id)
    data_session = representative_session(last_dates)
    ranked = rank_results(scored_all, top_n=top_n)
    published_now = datetime.now(timezone.utc)

    for scored in scored_all:
        session.add(
            ScreeningResult(
                run_id=run_id,
                symbol=scored["symbol"],
                rank_overall=scored.get("rank_overall"),
                rank_distribution=scored.get("rank_distribution"),
                overall_score=scored["overall_score"],
                strong_score=scored["groups"]["strong"]["score"],
                accumulation_score=scored["groups"]["accumulation"]["score"],
                distribution_score=scored["groups"]["distribution"]["score"],
                assessment=scored["assessment"],
                hard_pass=scored["hard_pass"],
                ranking_eligible=scored["ranking_eligible"],
                payload=_result_payload(scored),
            )
        )

    # FR-SCR-06: flag data older than the expected session; data more than
    # max_stale_sessions behind is not published (WAITING_DATA).
    expected_session = target_session or data_session
    stale_sessions = count_stale_sessions(data_session, expected_session, calendar_for(settings))
    stale_reasons = ["DATA_SESSION_BEHIND_EXPECTED"] if stale_sessions else []
    eligible_count = sum(1 for s in scored_all if s["ranking_eligible"])
    # Never publish an empty board: an eligible_count==0 run (e.g. every
    # fetch failed) must not overwrite the previous published pointer.
    publish_blocked_reasons: list[str] = []
    if eligible_count == 0:
        publish_blocked_reasons.append("NO_ELIGIBLE_SYMBOLS")
    if stale_sessions > settings.max_stale_sessions:
        publish_blocked_reasons.append("DATA_SESSION_BEHIND_EXPECTED")
    if universe_source == UNIVERSE_SETTINGS_FALLBACK:
        publish_blocked_reasons.append("UNIVERSE_FALLBACK")
    provider_failures = [
        code for code in failures.values()
        if code != "VNSTOCK_INVALID_SYMBOL" and not code.startswith("SCORE_ERROR")
    ]
    failure_rate = len(provider_failures) / len(universe) if universe else 1.0
    if failure_rate > MAX_FETCH_FAILURE_RATE:
        publish_blocked_reasons.append("FETCH_FAILURE_RATE_EXCEEDED")
    if not index_bars:
        publish_blocked_reasons.append("INDEX_UNAVAILABLE")
    if any(_pointer_would_regress(session, s, expected_session) for s in {slot, "ALL"}):
        publish_blocked_reasons.append("OLDER_THAN_PUBLISHED")
    publish = not publish_blocked_reasons

    run.status = "PUBLISHED" if publish else "WAITING_DATA"
    run.target_session = expected_session
    run.data_session = data_session
    run.symbol_count = len(scored_all)
    run.eligible_count = eligible_count
    run.published_at = published_now if publish else None
    run.meta = {
        "failures": failures,
        "top_n": top_n,
        "universe_size": len(universe),
        "expected_session": expected_session,
        "stale_sessions": stale_sessions,
        "stale_reasons": stale_reasons,
        "publish_blocked_reasons": publish_blocked_reasons,
        "universe_source": universe_source,
        "exchange_coverage": round(len(fetched.get("exchanges", {})) / len(universe), 4) if universe else 0.0,
        "ceiling_locked_count": sum(1 for s in scored_all if s.get("ceiling_locked")),
        "bad_bar_count": sum(1 for s in scored_all if scoring.R_BAD_BAR in s.get("rejection_reasons", [])),
        "fetch_failure_rate": round(failure_rate, 4),
        "params_hash": params_hash(top_n, settings),
        "code_version": _code_version(),
    }

    if publish:
        # Atomic publish: pointer for this slot and for ALL move together.
        for publish_slot in {slot, "ALL"}:
            existing = session.get(PublishedScreening, publish_slot)
            if existing is None:
                session.add(PublishedScreening(slot=publish_slot, run_id=run_id, published_at=published_now))
            else:
                existing.run_id = run_id
                existing.published_at = published_now
    session.flush()

    return {
        "run_id": run_id,
        "slot": slot,
        "status": run.status,
        "data_session": data_session,
        "expected_session": expected_session,
        "stale_sessions": stale_sessions,
        "stale_reasons": stale_reasons,
        "publish_blocked_reasons": publish_blocked_reasons,
        "symbol_count": run.symbol_count,
        "eligible_count": run.eligible_count,
        "overall_top": [r["symbol"] for r in ranked["overall"]],
        "distribution_top": [r["symbol"] for r in ranked["distribution"]],
        "failures": failures,
    }


def _mark_failed(settings, run_id: str | None, slot: str, exc: Exception) -> None:
    """Record a FAILED run in a fresh short transaction."""
    try:
        with session_scope(settings) as fresh:
            run = fresh.get(ScreeningRun, run_id) if run_id else None
            if run is None:
                run = ScreeningRun(id=run_id, slot=slot, status="FAILED")
                fresh.add(run)
            run.status = "FAILED"
            run.error = f"{type(exc).__name__}: {exc}"
    except Exception:
        logger.exception("could not record FAILED run %s", run_id)


def _run_owned(slot, symbols, provider, settings, top_n, target_session=None) -> dict[str, Any]:
    # Phase 1: short transaction.
    with session_scope(settings) as session:
        run_id, duplicate = _begin_run(session, slot, target_session)
    if duplicate is not None:
        return duplicate
    assert run_id is not None
    try:
        # Phase 2: fetch + score with no DB transaction/connection held.
        fetched = _fetch_and_score(symbols, provider, settings, target_session)
    except Exception as exc:
        _mark_failed(settings, run_id, slot, exc)
        raise
    # Phase 3: short transaction. Re-check duplicate: a concurrent run for
    # the same slot/session may have published while we were fetching.
    try:
        with session_scope(settings) as session:
            _lock_slot_session(session, slot, target_session)
            existing = _published_for(session, slot, target_session)
            if existing is not None and existing.id != run_id:
                own = session.get(ScreeningRun, run_id)
                if own is not None:
                    own.status = "FAILED"
                    own.error = "DUPLICATE_PUBLISHED"
                return _duplicate_summary(existing)
            return _persist_run(session, run_id, slot, target_session, fetched, settings, top_n)
    except Exception as exc:
        _mark_failed(settings, run_id, slot, exc)
        raise


def _run(slot, symbols, provider, settings, top_n, session: Session, target_session=None) -> dict[str, Any]:
    """Caller-managed session path (tests): same phases, one transaction."""
    run_id, duplicate = _begin_run(session, slot, target_session)
    if duplicate is not None:
        return duplicate
    assert run_id is not None
    try:
        fetched = _fetch_and_score(symbols, provider, settings, target_session)
        return _persist_run(session, run_id, slot, target_session, fetched, settings, top_n)
    except Exception as exc:
        session.rollback()
        _mark_failed(settings, run_id, slot, exc)
        raise

def get_published_run(session: Session, slot: str) -> ScreeningRun | None:
    slot = (slot or "ALL").upper()
    published = session.get(PublishedScreening, slot)
    if published is None:
        return None
    return session.get(ScreeningRun, published.run_id)


def get_run_results(session: Session, run_id: str, group: str = "all") -> list[ScreeningResult]:
    stmt = select(ScreeningResult).where(ScreeningResult.run_id == run_id)
    group = (group or "all").lower()
    if group == "overall":
        stmt = stmt.where(ScreeningResult.rank_overall.is_not(None)).order_by(ScreeningResult.rank_overall)
    elif group == "distribution":
        stmt = stmt.where(ScreeningResult.rank_distribution.is_not(None)).order_by(ScreeningResult.rank_distribution)
    elif group == "strong":
        stmt = stmt.order_by(ScreeningResult.strong_score.desc(), ScreeningResult.symbol)
    elif group == "accumulation":
        stmt = stmt.order_by(ScreeningResult.accumulation_score.desc(), ScreeningResult.symbol)
    else:
        stmt = stmt.order_by(ScreeningResult.overall_score.desc(), ScreeningResult.symbol)
    return list(session.execute(stmt).scalars().all())
