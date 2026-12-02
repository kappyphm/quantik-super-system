"""Screening run pipeline.

Fetch universe -> fetch bars per symbol + VNINDEX (in-memory only) -> score ->
rank (overall + distribution, top_n) -> publish atomically to own Postgres.
Only scoring results are persisted; raw prices never touch the DB.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import session_scope
from app.models import PublishedScreening, ScreeningResult, ScreeningRun
from app.provider import RetryableProviderError, VnstockProvider
from app.scoring import rank_results, score_symbol

logger = logging.getLogger(__name__)

VALID_SLOTS = ("AM", "PM", "ALL")

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_MARKET_CLOSE = time(15, 0)


def _previous_weekday(day: date) -> date:
    day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def expected_session_for(now: datetime, slot: str) -> str:
    """Most recent trading session whose data should exist at `now` (weekday calendar).

    AM runs mid-session, so the expected session is the previous trading day.
    PM/ALL expect today once the market has closed, otherwise the previous day.
    """
    local = now.astimezone(VN_TZ) if now.tzinfo else now.replace(tzinfo=VN_TZ)
    today = local.date()
    if slot == "AM":
        return _previous_weekday(today).isoformat()
    if today.weekday() < 5 and local.time() >= _MARKET_CLOSE:
        return today.isoformat()
    return _previous_weekday(today).isoformat()


def count_stale_sessions(data_session: str | None, expected_session: str | None) -> int:
    """Trading sessions (weekdays) in (data_session, expected_session]."""
    if not data_session or not expected_session or data_session >= expected_session:
        return 0
    day = date.fromisoformat(data_session)
    end = date.fromisoformat(expected_session)
    count = 0
    while day < end:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count += 1
    return count


def _resolve_universe(symbols: list[str] | None, provider, settings: Settings) -> list[str]:
    if symbols:
        return [s.strip().upper() for s in symbols if s and s.strip()]
    try:
        universe = provider.fetch_universe()
        if universe:
            return [s.strip().upper() for s in universe if s and s.strip()]
    except Exception as exc:  # provider down -> fall back to configured smoke list
        logger.warning("universe fetch failed (%s); falling back to settings.screening_symbols", exc)
    fallback = [s.strip().upper() for s in settings.screening_symbols.split(",") if s.strip()]
    if fallback:
        return fallback
    raise RetryableProviderError("UNIVERSE_UNAVAILABLE", "no symbols from provider or settings")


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
    otherwise a session_scope is opened here. Publishing is atomic: results
    and the published_screenings pointer commit together.
    """
    settings = settings or Settings()
    slot = (slot or "ALL").upper()
    if slot not in VALID_SLOTS:
        raise ValueError(f"invalid slot: {slot}")
    top_n = top_n if top_n is not None else settings.top_n
    provider = provider or VnstockProvider(settings)

    if session is not None:
        return _run(slot, symbols, provider, settings, top_n, session, now, expected_session)
    with session_scope(settings) as owned:
        return _run(slot, symbols, provider, settings, top_n, owned, now, expected_session)


def _run(slot, symbols, provider, settings, top_n, session: Session, now=None, expected_session=None) -> dict[str, Any]:
    run = ScreeningRun(slot=slot, status="RUNNING")
    session.add(run)
    session.flush()
    run_id = run.id
    try:
        universe = _resolve_universe(symbols, provider, settings)
        try:
            index_bars = provider.fetch_index_bars()
        except Exception as exc:
            logger.warning("VNINDEX fetch failed (%s); RS criteria will be UNAVAILABLE", exc)
            index_bars = None

        scored_all: list[dict[str, Any]] = []
        failures: dict[str, str] = {}
        data_session: str | None = None
        for symbol in universe:
            try:
                bars = provider.fetch_bars(symbol)
            except RetryableProviderError as exc:
                failures[symbol] = exc.code
                continue
            except Exception as exc:  # defensive: one bad symbol must not kill the run
                failures[symbol] = f"FETCH_ERROR:{type(exc).__name__}"
                continue
            if bars:
                last_date = str(bars[-1].get("date", ""))[:10]
                if data_session is None or last_date > data_session:
                    data_session = last_date
            try:
                scored_all.append(score_symbol(symbol, bars, index_bars))
            except Exception as exc:  # one bad symbol must not kill the run
                logger.warning("scoring failed for %s (%s)", symbol, exc)
                failures[symbol] = f"SCORE_ERROR:{type(exc).__name__}"
                continue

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
        if expected_session is None:
            expected_session = expected_session_for(now, slot) if now is not None else data_session
        stale_sessions = count_stale_sessions(data_session, expected_session)
        stale_reasons = ["DATA_SESSION_BEHIND_EXPECTED"] if stale_sessions else []
        eligible_count = sum(1 for s in scored_all if s["ranking_eligible"])
        # Never publish an empty board: an eligible_count==0 run (e.g. every
        # fetch failed) must not overwrite the previous published pointer.
        publish_blocked_reasons: list[str] = []
        if eligible_count == 0:
            publish_blocked_reasons.append("NO_ELIGIBLE_SYMBOLS")
        if stale_sessions > settings.max_stale_sessions:
            publish_blocked_reasons.append("DATA_SESSION_BEHIND_EXPECTED")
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
    except Exception as exc:
        session.rollback()
        # Record the failed run in a fresh transaction so the failure is visible.
        try:
            with session_scope(settings) as fresh:
                fresh.add(
                    ScreeningRun(
                        id=run_id,
                        slot=slot,
                        status="FAILED",
                        error=f"{type(exc).__name__}: {exc}",
                    )
                )
        except Exception:
            logger.exception("could not record FAILED run %s", run_id)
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
