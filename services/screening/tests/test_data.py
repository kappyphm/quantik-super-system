import numpy as np
import pandas as pd
import pytest
from synth import bars_from_close

from quantik_screening.data import flag_lock_days, prepare, validate_ohlcv


def good(n=30):
    return bars_from_close(np.full(n, 100.0))


def test_valid():
    assert validate_ohlcv(good()).ok


@pytest.mark.parametrize(
    ("mut", "reason"),
    [
        (lambda d: d.drop(columns="volume"), "MISSING_COLUMNS"),
        (lambda d: d.iloc[:0], "EMPTY"),
        (lambda d: d.reset_index(drop=True), "INDEX_NOT_DATETIME"),
        (lambda d: d.iloc[[0, 0, 1, 2]], "DUPLICATE_DATES"),
        (lambda d: d.iloc[::-1], "INDEX_NOT_INCREASING"),
        (lambda d: d.assign(close=np.where(np.arange(len(d)) == 3, np.nan, d.close)), "NON_FINITE_VALUES"),
        (lambda d: d.assign(low=np.where(np.arange(len(d)) == 3, -1.0, d.low)), "NON_POSITIVE_PRICE"),
        (lambda d: d.assign(high=np.where(np.arange(len(d)) == 3, 50.0, d.high)), "HIGH_LOW_DO_NOT_ENCLOSE"),
        (lambda d: d.assign(volume=np.where(np.arange(len(d)) == 3, -5.0, d.volume)), "NEGATIVE_VOLUME"),
    ],
)
def test_invalid(mut, reason):
    v = validate_ohlcv(mut(good()))
    assert not v.ok
    assert any(r.startswith(reason) for r in v.reasons)


def test_lock_flags():
    c = np.array([100.0, 107.0, 107.0, 99.5])
    df = bars_from_close(c)
    df.loc[df.index[1], "high"] = 107.0
    df.loc[df.index[3], ["low", "close"]] = 99.5
    r = df["close"].pct_change()
    ceil, floor = flag_lock_days(df, r, "HOSE")
    assert ceil.tolist() == [False, True, False, False]
    assert floor.tolist() == [False, False, False, True]
    # floor lock on HNX: -10%
    df2 = bars_from_close(np.array([100.0, 90.0]))
    df2.loc[df2.index[1], "low"] = 90.0
    _, floor2 = flag_lock_days(df2, df2["close"].pct_change(), "HNX")
    assert floor2.tolist() == [False, True]
    # 7% HNX move is not a lock
    df3 = bars_from_close(np.array([100.0, 107.0]))
    df3.loc[df3.index[1], "high"] = 107.0
    ceil3, _ = flag_lock_days(df3, df3["close"].pct_change(), "HNX")
    assert not ceil3.any()


def test_prepare_flags_errors_and_rebuilds_price():
    c = np.full(30, 100.0)
    c[10:] = 140.0  # +40% jump: data error
    df = bars_from_close(c)
    p = prepare("X", df, "HOSE")
    assert p.error_flag.sum() == 1
    assert p.ret.iloc[10] == 0.0
    assert p.price.iloc[-1] == pytest.approx(1.0)
    assert p.value.iloc[0] == 100.0 * 1000.0


def test_prepare_invalid_raises():
    with pytest.raises(ValueError, match="NEGATIVE_VOLUME"):
        prepare("X", good().assign(volume=-1.0), "HOSE")


def test_prepare_returns_have_nan_first_only():
    p = prepare("X", good(), "UPCOM")
    assert np.isnan(p.ret.iloc[0]) and p.ret.iloc[1:].notna().all()
    assert isinstance(p.bars.index, pd.DatetimeIndex)
