from datetime import datetime

from app.config import Settings
from app.scheduler import TZ, _next_trigger


def test_scheduler_disabled_by_default():
    assert Settings().screening_scheduler_enabled is False


def test_next_trigger_same_day_am():
    now = datetime(2026, 12, 1, 9, 0, tzinfo=TZ)  # Tuesday
    when, slot = _next_trigger(now)
    assert slot == "AM"
    assert (when.hour, when.minute) == (11, 30)
    assert when.date() == now.date()


def test_next_trigger_after_am_goes_pm():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=TZ)
    when, slot = _next_trigger(now)
    assert slot == "PM"
    assert (when.hour, when.minute) == (15, 0)


def test_next_trigger_skips_weekend():
    now = datetime(2026, 12, 4, 16, 0, tzinfo=TZ)  # Friday after PM
    when, slot = _next_trigger(now)
    assert slot == "AM"
    assert when.weekday() == 0  # Monday
    assert when.date().isoformat() == "2026-12-07"


def test_loop_survives_an_error_while_computing_the_next_trigger(monkeypatch):
    import app.scheduler as scheduler

    ran: list[str] = []
    answers = iter([RuntimeError("database down"), "PM"])

    def next_trigger(now, shadow=False):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return now, answer

    def run_session(slot):
        ran.append(slot)
        scheduler._stop_event.set()

    monkeypatch.setattr(scheduler, "RETRY_SECONDS", 0)
    monkeypatch.setattr(scheduler, "_next_trigger", next_trigger)
    monkeypatch.setattr(scheduler, "run_session", run_session)
    scheduler._stop_event.clear()
    scheduler._loop()
    assert ran == ["PM"]
