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
