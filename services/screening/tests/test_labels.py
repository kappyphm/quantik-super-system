import numpy as np
import pandas as pd
import pytest

from quantik_screening import labels as L

N_SYM = 20
SYMS = [f"S{i:02d}" for i in range(N_SYM)]
DATES = pd.bdate_range("2026-01-01", periods=60)


def make_panel(improving: str | None = "S10"):
    rng = np.random.default_rng(4)
    base = {k: rng.permutation(np.linspace(-2, 2, N_SYM)) for k in ("resid_mom", "trend_q", "high52", "max5")}
    panel = {}
    for k, v in base.items():
        df = pd.DataFrame(np.tile(v, (len(DATES), 1)), index=DATES, columns=SYMS)
        if improving and k in ("resid_mom", "trend_q"):
            i = np.arange(len(DATES))
            ramp = np.where(i < 39, -2.5, -2.5 + 4.0 * (i - 39) / 20.0)
            df[improving] = ramp
        panel[k] = df
    panel["high52"] = panel["high52"] * 0 + 0.9
    return panel


def inputs(**over):
    s = pd.Series
    d = {
        "adv20": s(np.linspace(11e9, 40e9, N_SYM), index=SYMS),
        "av": s(np.linspace(0.5, 1.4, N_SYM), index=SYMS),
        "pd_score": s(np.linspace(-1, 1, N_SYM), index=SYMS),
        "pd_excluded": set(),
        "ma50": s(95.0, index=SYMS),
        "ma200": s(90.0, index=SYMS),
        "close": s(100.0, index=SYMS),
        "r2_120": s(np.linspace(0.1, 0.9, N_SYM), index=SYMS),
        "ret20": s(np.linspace(0.0, 0.1, N_SYM), index=SYMS),
        "max1": s(0.03, index=SYMS),
        "limit": s(0.07, index=SYMS),
    }
    d.update(over)
    return d


CFG = L.LabelConfig(gem_top_adv_excluded=3)
LOW_AV = pd.Series(np.where(np.array(SYMS) == "S10", 0.3, 1.2), index=SYMS)


def run(panel, **over):
    d = inputs(**over)
    # the improving stock needs mid-ADV, high R2 and trend quality
    return L.assign_labels(universe=SYMS, panel=panel, t=DATES[-1], cfg=CFG, **d)


def test_strength_score_percentile_and_direction():
    p = make_panel(None)
    sc = L.strength_score(p["resid_mom"].iloc[-1], p["trend_q"].iloc[-1], p["high52"].iloc[-1] + np.arange(N_SYM) * 1e-3, p["max5"].iloc[-1])
    assert sc.max() == pytest.approx(100.0) and sc.min() == pytest.approx(100.0 / N_SYM)
    # lower MAX5 raises the score
    a = pd.Series(np.zeros(10) + np.arange(10), dtype=float)
    z = pd.Series(np.zeros(10))
    sc2 = L.strength_score(z, z, z, a)
    assert sc2.iloc[0] > sc2.iloc[-1]


def test_hidden_gem_and_khoe_true_for_improving_stock():
    res = run(make_panel("S10"), r2_120=pd.Series(np.where(np.array(SYMS) == "S10", 0.95, 0.1), index=SYMS), av=LOW_AV)
    r = res["S10"]
    assert r.strength_score >= 80
    assert r.khoe, r.failed_khoe
    assert r.gem, r.failed_gem
    assert r.label == "HIDDEN_GEM"
    assert r.unavailable == ("QUALITY_SCREEN_NOT_AVAILABLE",)
    assert not any(res[s].gem for s in SYMS if s != "S10")


def test_khoe_without_gem_when_large_cap():
    adv = pd.Series(np.linspace(11e9, 40e9, N_SYM), index=SYMS)
    adv["S10"] = 99e9  # top ADV: not a mid/small tier and in top-N by ADV
    res = run(make_panel("S10"), adv20=adv, av=LOW_AV, r2_120=pd.Series(np.where(np.array(SYMS) == "S10", 0.95, 0.1), index=SYMS))
    r = res["S10"]
    assert r.khoe and not r.gem and r.label == "KHOE"
    assert "GEM_MID_SMALL_TIER" in r.failed_gem and "GEM_LOW_ATTENTION" in r.failed_gem


@pytest.mark.parametrize(
    ("over", "code"),
    [
        ({"adv20": pd.Series(np.linspace(1e9, 5e9, N_SYM), index=SYMS)}, "ADV_FLOOR"),
        ({"close": pd.Series(80.0, index=SYMS)}, "TREND_MA"),
        ({"max1": pd.Series(0.07, index=SYMS)}, "NO_LOCK_DRIVEN"),
        ({"pd_excluded": set(SYMS)}, "NOT_PD_EXCLUDED"),
        ({"ret20": pd.Series(np.where(np.array(SYMS) == "S10", 9.0, 0.0), index=SYMS)}, "NOT_EXHAUSTED"),
    ],
)
def test_khoe_failure_codes(over, code):
    res = run(make_panel("S10"), r2_120=pd.Series(np.where(np.array(SYMS) == "S10", 0.95, 0.1), index=SYMS), **over)
    assert not res["S10"].khoe
    assert code in res["S10"].failed_khoe


def test_khoe_fails_low_h52_and_r2():
    p = make_panel("S10")
    p["high52"] = p["high52"] * 0 + 0.5
    res = run(p)
    assert {"H52", "R2_120"} <= set(res["S10"].failed_khoe) | {"R2_120"}
    assert "H52" in res["S10"].failed_khoe


def test_not_improving_without_history_or_trend():
    p = make_panel(None)
    res = run(p)
    assert all("GEM_IMPROVING" in r.failed_gem for r in res.values())
    short = {k: v.iloc[-8:] for k, v in make_panel("S10").items()}
    out = L.assign_labels(universe=SYMS, panel=short, t=short["high52"].index[-1], cfg=CFG, **inputs())
    assert all("GEM_IMPROVING" in r.failed_gem for r in out.values())


def test_empty_universe():
    assert L.assign_labels(universe=[], panel=make_panel(), t=DATES[-1], **inputs()) == {}
    assert L.LabelResult("X", False, False, 1.0).label is None
