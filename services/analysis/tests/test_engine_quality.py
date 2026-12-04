from datetime import date

import numpy as np
import pandas as pd
from engine_synth import make_ohlcv, sim_gjr

from quantik_analysis import quality


def base(n=200):
    return make_ohlcv(np.clip(sim_gjr(n), -0.06, 0.06))


def test_clean_data_passes():
    q = quality.audit(base())
    assert q.status == "PASS" and q.score == 100 and q.issues == ()


def test_hard_fails():
    d = base()
    assert quality.audit(d.drop(columns=["volume"])).status == "FAIL"
    bad = d.copy()
    bad.iloc[5, 0] = np.nan
    assert "NON_FINITE_VALUES" in quality.audit(bad).fail_reasons
    neg = d.copy()
    neg.iloc[5, 4] = -1
    assert "NEGATIVE_VOLUME" in quality.audit(neg).fail_reasons
    assert "INDEX_NOT_INCREASING" in quality.audit(d.iloc[::-1]).fail_reasons
    assert "INDEX_NOT_DATETIME" in quality.audit(d.reset_index(drop=True)).fail_reasons
    assert "EMPTY" in quality.audit(d.iloc[0:0]).fail_reasons
    fut = quality.audit(d, as_of=date(2020, 1, 1))
    assert "FUTURE_DATA" in fut.fail_reasons


def test_penalties():
    d = base()
    assert quality.audit(d.iloc[:50]).issues == ("SHORT_HISTORY",)
    assert quality.audit(d.iloc[:50]).score == 65
    ohlc = d.copy()
    ohlc.iloc[10, ohlc.columns.get_loc("high")] = ohlc.iloc[10]["low"] * 0.5
    q = quality.audit(ohlc)
    assert "INVALID_OHLC" in q.issues and q.score == 95
    nonpos = d.copy()
    nonpos.iloc[10, ohlc.columns.get_loc("open")] = 0.0
    q = quality.audit(nonpos)
    assert "NON_POSITIVE_PRICE" in q.issues
    zero = d.copy()
    zero.iloc[-10:, zero.columns.get_loc("volume")] = 0.0
    assert "ZERO_VOLUME_RATIO" in quality.audit(zero).issues
    dup = pd.concat([d, d.iloc[[3, 4]]]).sort_index()
    q = quality.audit(dup)
    assert "DUPLICATE_DATES" in q.issues and q.score == 96
    gappy = d.iloc[np.r_[0:20, 150:200]]
    assert "MISSING_SESSIONS" in quality.audit(gappy).issues


def test_stale_data_and_status_bands():
    d = base()
    last = d.index[-1].date()
    fresh = quality.audit(d, as_of=last)
    assert fresh.details["stale_bdays"] == 0 and fresh.status == "PASS"
    stale = quality.audit(d, as_of=date(last.year + 1, 1, 1))
    assert "STALE_DATA" in stale.issues and stale.status == "WARN"
    both = quality.audit(d.iloc[:50], as_of=date(last.year + 1, 1, 1))
    assert both.score == 30 and both.status == "FAIL"


def test_lock_flags():
    d = base(60)
    lim = 0.07
    c = d["close"].copy()
    c.iloc[30] = c.iloc[29] * (1 + lim)
    c.iloc[40] = c.iloc[39] * (1 - lim)
    d["close"] = c
    d["high"] = d[["high", "close"]].max(axis=1)
    d["low"] = d[["low", "close"]].min(axis=1)
    d.iloc[30, d.columns.get_loc("high")] = c.iloc[30]
    d.iloc[40, d.columns.get_loc("low")] = c.iloc[40]
    f = quality.lock_flags(d, "HOSE")
    assert f.iloc[30] == 1 and f.iloc[40] == -1
    q = quality.audit(d)
    assert q.n_lock_ceiling >= 1 and q.n_lock_floor >= 1
    d.iloc[-1, d.columns.get_loc("close")] = d["close"].iloc[-2] * 1.07
    d.iloc[-1, d.columns.get_loc("high")] = d["close"].iloc[-1]
    assert quality.audit(d).last_day_lock == 1


def test_normalize_frame_dedups_and_lowercases():
    d = base(10)
    d.columns = [c.upper() for c in d.columns]
    out = quality.normalize_frame(pd.concat([d, d.iloc[[0]]]).iloc[::-1])
    assert list(out.columns) == ["open", "high", "low", "close", "volume"]
    assert out.index.is_unique and out.index.is_monotonic_increasing
