"""Lịch chạy quét lọc theo phiên AM/PM (Asia/Ho_Chi_Minh).

AM trigger 11:30, PM trigger 15:00 on weekdays. Stdlib-only loop in a daemon
thread; start_scheduler() is opt-in (main.py does not start it automatically,
tests never run it).
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
TRIGGERS = (("AM", time(11, 30)), ("PM", time(15, 0)))

_stop_event = threading.Event()
_thread: threading.Thread | None = None


def run_session(slot: str) -> dict:
    """Run one screening session now (used by the scheduler and manually)."""
    from app.pipeline import run_screening

    logger.info("screening session %s starting", slot)
    summary = run_screening(slot=slot, now=datetime.now(TZ))
    logger.info("screening session %s run %s status %s", slot, summary["run_id"], summary["status"])
    return summary


def _next_trigger(now: datetime) -> tuple[datetime, str]:
    candidates: list[tuple[datetime, str]] = []
    for day_offset in range(0, 8):
        day = (now + timedelta(days=day_offset)).date()
        if day.weekday() >= 5:  # Sat/Sun: no trading session
            continue
        for slot, at in TRIGGERS:
            when = datetime.combine(day, at, tzinfo=TZ)
            if when > now:
                candidates.append((when, slot))
        if candidates:
            break
    return min(candidates)


def _loop() -> None:
    while not _stop_event.is_set():
        now = datetime.now(TZ)
        when, slot = _next_trigger(now)
        wait = max(0.0, (when - now).total_seconds())
        logger.info("next screening trigger %s at %s", slot, when.isoformat())
        if _stop_event.wait(timeout=wait):
            return
        try:
            run_session(slot)
        except Exception:
            logger.exception("screening session %s failed", slot)


def start_scheduler() -> threading.Thread:
    global _thread
    if _thread is not None and _thread.is_alive():
        return _thread
    _stop_event.clear()
    _thread = threading.Thread(target=_loop, name="screening-scheduler", daemon=True)
    _thread.start()
    return _thread


def stop_scheduler() -> None:
    _stop_event.set()
