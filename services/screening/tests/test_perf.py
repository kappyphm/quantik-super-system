"""Performance benchmark: 1,500 symbols x 400 bars. Run with ``uv run pytest --runslow -s``."""

import datetime as dt
import time

import pytest
from synth import FakeSource

from quantik_screening.pipeline import Slot, run_screening

LIMIT_SECONDS = 60.0


@pytest.mark.slow
def test_run_1500_symbols_under_a_minute():
    src = FakeSource(n_symbols=1500, n_bars=400)
    t0 = time.perf_counter()
    run = run_screening(src, dt.date(2026, 12, 4), Slot.PM)
    elapsed = time.perf_counter() - t0
    print(f"\nrun_screening 1500 symbols x 400 bars: {elapsed:.1f}s")
    assert len(run.results) == 1500
    assert elapsed < LIMIT_SECONDS
