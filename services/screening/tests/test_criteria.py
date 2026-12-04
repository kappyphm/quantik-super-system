"""Every one of the 21 criteria: TRUE, FALSE and UNAVAILABLE cases on hand-built bars."""

import numpy as np
import pandas as pd
import pytest
from synth import bars_from_close, calendar

from quantik_screening import criteria as C
from quantik_screening.criteria import Reason, State, evaluate_criteria
from quantik_screening.features import compute_features, local_extrema

N = 45


def flat(n=N, price=100.0, vol=1000.0):
    return bars_from_close(np.full(n, price), vol)


def set_last(df, **cols):
    df = df.copy()
    for k, v in cols.items():
        df.iloc[-len(v):, df.columns.get_loc(k)] = v
    if "low" not in cols:
        df["low"] = np.minimum(df["low"], np.minimum(df["open"], df["close"]))
    if "high" not in cols:
        df["high"] = np.maximum(df["high"], np.maximum(df["open"], df["close"]))
    return df


def idx_flat(n=N):
    return pd.Series(1000.0, index=calendar(n))


def state(df, cid, index_close=None):
    return evaluate_criteria(df, index_close)[cid]


def rising_zigzag(n=N, slope=0.5):
    i = np.arange(n)
    base = 100 + slope * i
    df = bars_from_close(base)
    df["high"] = base + np.where(i % 4 == 2, 3.0, 0.2)
    df["low"] = base - np.where(i % 4 == 0, 3.0, 0.2)
    return df


def alt_volume(down_vol, up_vol):
    c = np.full(N, 100.0)
    v = np.full(N, 1000.0)
    for k in range(10):
        j = N - 10 + k
        c[j] = c[j - 1] * (0.99 if k % 2 else 1.01)
        v[j] = down_vol if k % 2 else up_vol
    return bars_from_close(c, v)


def spike_vol(positions, vol=5000.0):
    v = np.full(N, 1000.0)
    for p in positions:
        v[p] = vol
    return bars_from_close(np.full(N, 100.0), v)


def a7_true():
    df = flat()
    df.iloc[-3, df.columns.get_loc("low")] = 90.0
    df.iloc[-3, df.columns.get_loc("open")] = 99.0
    df.iloc[-3, df.columns.get_loc("close")] = 100.0
    return df


def d3_true():
    df = flat()
    df.iloc[-4, df.columns.get_loc("high")] = 105.0
    return df


def a6_false():
    c = np.where(np.arange(60) % 2 == 0, 100.0, 130.0)
    return bars_from_close(c)


def up_idx_stock(delta):
    c = np.full(N, 100.0)
    c[-1] = 100.0 * (1 + delta)
    return bars_from_close(c)


def s7_stock(delta):
    c = np.full(N, 100.0)
    c[-1] = 100.0 * (1 + delta)
    c[-11:-1] = 100.0
    return bars_from_close(c)


CASES = {
    "S1_RS_market": (lambda: up_idx_stock(0.01), lambda: up_idx_stock(-0.01)),
    "S2_vol_spike": (lambda: set_last(flat(), volume=[3000.0]), flat),
    "S3_near_high20": (flat, lambda: set_last(flat(), close=[90.0])),
    "S4_vol_dry_pullback": (lambda: set_last(flat(), volume=[500.0] * 5), lambda: set_last(flat(), volume=[2000.0] * 5)),
    "S5_breakout_high20": (lambda: set_last(flat(), close=[110.0], high=[110.0]), flat),
    "S6_hh_hl_structure": (rising_zigzag, lambda: rising_zigzag(slope=-0.5)),
    "S7_RS_10d": (lambda: s7_stock(0.05), lambda: s7_stock(0.0)),
    "A1_tight_range": (flat, lambda: set_last(flat(), high=[130.0])),
    "A2_vol_declining": (lambda: set_last(flat(), volume=[500.0] * 5), lambda: set_last(flat(), volume=[2000.0] * 5)),
    "A3_absorption": (lambda: spike_vol([N - 5], 10000.0), flat),
    "A4_above_ma20": (lambda: set_last(flat(), close=[105.0]), lambda: set_last(flat(), close=[95.0])),
    "A5_near_resistance": (flat, lambda: set_last(flat(), close=[80.0])),
    "A6_long_accumulation": (lambda: flat(60), a6_false),
    "A7_spring": (a7_true, flat),
    "D1_vol_no_price_up": (lambda: set_last(flat(), volume=[10000.0]), flat),
    "D2_long_upper_shadow": (lambda: set_last(flat(), high=[104.0], low=[99.0]), flat),
    "D3_failed_breakout": (d3_true, flat),
    "D4_vol_on_down": (lambda: alt_volume(2000.0, 500.0), lambda: alt_volume(500.0, 2000.0)),
    "D5_below_ma20": (lambda: set_last(flat(), close=[95.0]), lambda: set_last(flat(), close=[105.0])),
    "D6_drop_from_peak": (lambda: set_last(flat(), close=[90.0]), flat),
    "D7_multi_dist_sessions": (lambda: spike_vol([N - 8, N - 5, N - 2]), lambda: spike_vol([N - 8, N - 2])),
}


def test_all_21_defined():
    assert set(CASES) == set(C.RULES)
    assert len(C.RULES) == 21
    assert C.LAYER == "descriptive"
    groups = [g for g, _ in C.RULES.values()]
    assert [groups.count(g) for g in C.GROUPS] == [7, 7, 7]


@pytest.mark.parametrize("cid", list(CASES))
def test_true_and_false(cid):
    make_true, make_false = CASES[cid]
    ix = idx_flat(len(make_true()))
    t = state(make_true(), cid, ix)
    ix_f = idx_flat(len(make_false()))
    f = state(make_false(), cid, ix_f)
    assert (t.state, t.reason) == (State.TRUE, None), (cid, t)
    assert (f.state, f.reason) == (State.FALSE, None), (cid, f)


@pytest.mark.parametrize("cid", list(C.RULES))
def test_unavailable_insufficient_history(cid):
    need = C.RULES[cid][1]
    short = flat(need - 1) if need > 1 else flat(0)
    if need == 1:
        pytest.skip("single-bar criterion has no insufficient-history case")
    r = state(short, cid, idx_flat(need - 1))
    assert r.state is State.UNAVAILABLE
    assert r.reason is Reason.INSUFFICIENT_HISTORY
    assert r.min_sessions == need
    ok = state(flat(need), cid, idx_flat(need))
    assert ok.reason is not Reason.INSUFFICIENT_HISTORY


@pytest.mark.parametrize("cid", list(C.RULES))
def test_unavailable_invalid_bars(cid):
    bad = flat().assign(volume=-1.0)
    r = state(bad, cid)
    assert (r.state, r.reason) == (State.UNAVAILABLE, Reason.INVALID_OR_MISSING_BARS)


def test_unavailable_input_and_comparison_reasons():
    assert state(flat(), "S1_RS_market").reason is Reason.NO_COMPARISON_SESSIONS
    assert state(flat(), "S7_RS_10d").reason is Reason.NO_COMPARISON_SESSIONS
    # index lacking the last date: no forward fill
    ix = idx_flat().iloc[:-1]
    assert state(flat(), "S1_RS_market", ix).reason is Reason.NO_COMPARISON_SESSIONS
    # H == L bar has no shadow ratio
    lock = set_last(flat(), high=[100.0], low=[100.0])
    r = state(lock, "D2_long_upper_shadow")
    assert (r.state, r.reason) == (State.UNAVAILABLE, Reason.INPUT_UNAVAILABLE)
    # no up and no down sessions in the last 10
    assert state(flat(), "D4_vol_on_down").reason is Reason.NO_COMPARISON_SESSIONS
    # zero volume window gives no ratio
    z = flat(vol=0.0)
    assert state(z, "S2_vol_spike").reason is Reason.INPUT_UNAVAILABLE


def test_group_scores_assess_and_eligibility():
    res = evaluate_criteria(set_last(flat(), close=[90.0]))
    g = C.score_groups(res, hard_pass=True)
    assert set(g) == set(C.GROUPS)
    for grp in g.values():
        assert grp.true_count + grp.false_count + grp.unavailable_count == 7
        assert grp.score == pytest.approx(grp.true_count / 7 * 100)
    assert g["strong"].unavailable_count == 2  # S1/S7 without an index
    assert not g["strong"].ranking_eligible
    assert g["distribution"].unavailable_count == 1  # D4 has no up/down sessions
    assert g["accumulation"].ranking_eligible
    assert not C.score_groups(res, hard_pass=False)["accumulation"].ranking_eligible
    assert C.overall_score(g) == max(g["strong"].score, g["accumulation"].score)


@pytest.mark.parametrize(
    ("s", "a", "d", "label"),
    [(60, 0, 60, "DISTRIBUTION"), (60, 0, 20, "STRONG"), (0, 60, 20, "ACCUMULATION"),
     (60, 0, 45, "LEAN_STRONG"), (45, 45, 45, "LEAN_STRONG"), (10, 45, 50, "LEAN_ACCUM"), (10, 10, 10, "NEUTRAL")],
)
def test_assess_thresholds(s, a, d, label):
    mk = lambda g, sc: C.GroupScore(g, 0, 0, 0, 1.0, sc, True)
    groups = {"strong": mk("strong", s), "accumulation": mk("accumulation", a), "distribution": mk("distribution", d)}
    assert C.assess(groups) == label


def test_hard_pass():
    assert C.hard_pass(flat(30, vol=100_000.0))
    assert not C.hard_pass(flat(30, vol=99_999.0))
    assert not C.hard_pass(flat(10, vol=1e9))


def test_features_do_not_look_ahead(rng):
    n = 80
    c = 100 * np.cumprod(1 + rng.normal(0, 0.01, n))
    df = bars_from_close(c, rng.uniform(500, 1500, n))
    ix = pd.Series(1000 * np.cumprod(1 + rng.normal(0, 0.01, n)), index=df.index)
    full = compute_features(df, ix)
    for t in (30, 50, 79):
        part = compute_features(df.iloc[: t + 1], ix.iloc[: t + 1])
        pd.testing.assert_series_equal(full.iloc[t], part.iloc[-1], check_names=False)
    # corrupting the future leaves criteria at t unchanged
    t = 60
    df2 = df.copy()
    df2.iloc[t + 1 :, :4] *= 1.5
    a = evaluate_criteria(df.iloc[: t + 1], ix.iloc[: t + 1])
    b = evaluate_criteria(df2.iloc[: t + 1], ix.iloc[: t + 1])
    assert a == b


def test_local_extrema_short():
    p, t = local_extrema(np.array([1.0, 2.0]), np.array([1.0, 2.0]))
    assert len(p) == 0 and len(t) == 0
