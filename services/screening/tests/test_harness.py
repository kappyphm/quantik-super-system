import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest
from study_data import study_panel
from synth import FakeSource

from quantik_screening.pipeline import ScreeningConfig, Slot, run_screening
from quantik_screening.validation import harness as H
from quantik_screening.validation.gates import Tier

N, HOLD = 900, 150
CFG = {"holdout_sessions": HOLD, "n_boot": 200}


@pytest.fixture(scope="module")
def planted():
    return study_panel(True)


@pytest.fixture(scope="module")
def planted_report(planted):
    return H.run_study(*planted, H.StudyConfig(**CFG))


def test_planted_signal_is_found(planted_report):
    r = planted_report
    assert r.tier in (Tier.EXPERIMENTAL, Tier.VERIFIED)
    assert r.gate_inputs.nw_t >= 3.0 and r.gate_inputs.mean_ic_21 >= 0.02
    assert r.gate_inputs.quantile_rho >= 0.7 and r.gate_inputs.pbo <= 0.2
    assert r.gate_inputs.top_quintile_excess_ew > 0.03
    assert r.robustness["all_ok"] and r.signs["ivol63"] == -1
    assert r.split["holdout_status"] == "LOCKED" and r.holdout is None
    assert r.n_trials == 3 + 13 * 2 + 13 * 2 and 1 < r.effective_n < r.n_trials
    assert "LESS_THAN_8_YEARS" in r.warnings
    assert abs(sum(r.weights[0].values()) - 1.0) < 1e-9
    assert r.top_n["n"] == 20 and r.top_n["oos_net_ann"] is not None


def test_report_is_json_and_attachable_to_screening(planted_report):
    data = json.loads(planted_report.to_json())
    assert data["tier"] == planted_report.tier.value and "trials" in data and data["holdout"] is None
    src = FakeSource()
    run = run_screening(src, dt.date(2026, 12, 4), Slot.PM, ScreeningConfig(gate_report=planted_report.gate_report))
    assert run.composite_tier is planted_report.tier


def test_noise_is_descriptive():
    r = H.run_study(*study_panel(False), H.StudyConfig(**CFG))
    assert r.tier is Tier.DESCRIPTIVE
    assert not r.robustness["all_ok"] and r.gate_report.results["nw_t"] is False
    assert "robustness" in r.gate_report.results


def test_holdout_is_not_read_before_unlock(planted, planted_report):
    prep, _ix = planted
    h0 = N - HOLD
    poisoned = study_panel(True, redraw_from=h0)
    assert poisoned[0]["P000"].price.iloc[h0 + 10] != prep["P000"].price.iloc[h0 + 10]
    locked = H.run_study(*poisoned, H.StudyConfig(**CFG))
    assert locked.to_json() == planted_report.to_json()  # holdout content cannot influence it


def test_unlock_reads_once_and_leaves_pre_holdout_unchanged(planted, planted_report):
    lock = H.HoldoutLock()
    with pytest.raises(H.HoldoutLocked):
        lock.consume()
    lock.unlock()
    r = H.run_study(*planted, H.StudyConfig(**CFG, holdout_lock=lock))
    assert lock.consumed and r.holdout is not None and r.split["holdout_status"] == "READ"
    assert r.holdout["mean_ic_21"] > 0 and r.holdout["n_periods"] > 10
    a, b = planted_report.to_dict(), r.to_dict()
    for k in ("holdout", "split"):
        a.pop(k)
        b.pop(k)
    assert a == b
    with pytest.raises(H.HoldoutAlreadyUsed):
        H.run_study(*planted, H.StudyConfig(**CFG, holdout_lock=lock))
    # a still-locked lock does not open the holdout
    assert H.run_study(*planted, H.StudyConfig(**CFG, holdout_lock=H.HoldoutLock())).holdout is None
    # the holdout read really uses the holdout data
    poisoned = study_panel(True, redraw_from=N - HOLD)
    lock2 = H.HoldoutLock()
    lock2.unlock()
    r2 = H.run_study(*poisoned, H.StudyConfig(**CFG, holdout_lock=lock2))
    assert r2.holdout != r.holdout


def segments_for(prep, ix, cfg):
    calendar = pd.DatetimeIndex(sorted(set().union(*(p.bars.index for p in prep.values()))))
    h0 = len(calendar) - cfg.holdout_sessions
    pre = {s: H._cut(p, calendar[h0]) for s, p in prep.items()}
    f = H._frames(pre, ix[ix.index < calendar[h0]], cfg)
    n_pre = len(f.price)
    is_end = int(n_pre * cfg.is_fraction)
    rows = H._signal_rows(n_pre, cfg)
    return f, rows, is_end, n_pre, H._segments(f, rows, cfg, is_end, n_pre)


def test_weights_learn_from_is_only():
    cfg = H.StudyConfig(**CFG)
    base = study_panel(True)
    is_end = int((N - HOLD) * cfg.is_fraction)
    other = study_panel(True, redraw_from=is_end)
    s_a = segments_for(*base, cfg)[4][0]
    s_b = segments_for(*other, cfg)[4][0]
    pd.testing.assert_frame_equal(s_a.ic_history, s_b.ic_history)
    assert s_a.signs == s_b.signs
    # control: learning past the IS end does change the numbers
    f_a, rows, _, _, _ = segments_for(*base, cfg)
    f_b = segments_for(*other, cfg)[0]
    late_a = H._raw_ic(f_a, rows, cfg, is_end + 150)
    late_b = H._raw_ic(f_b, rows, cfg, is_end + 150)
    assert not late_a.equals(late_b)


def test_walk_forward_segments_use_data_before_refit_only():
    cfg = H.StudyConfig(**CFG, walk_forward=True, refit_every=100)
    n_pre = N - HOLD
    is_end = int(n_pre * cfg.is_fraction)
    start1 = is_end + 100
    base = segments_for(*study_panel(True), cfg)[4]
    other = segments_for(*study_panel(True, redraw_from=start1), cfg)[4]
    assert len(base) >= 3 and base[1].start == start1
    for i in (0, 1):
        pd.testing.assert_frame_equal(base[i].ic_history, other[i].ic_history)
    assert not base[2].ic_history.equals(other[2].ic_history)


def test_walk_forward_and_learned_signs_run():
    cfg = H.StudyConfig(**CFG, walk_forward=True, refit_every=120, learn_signs=True,
                        composite=H.CompositeConfig(weighting="ew"))
    r = H.run_study(*study_panel(True), cfg)
    assert len(r.weights) >= 2
    assert r.signs["ivol63"] == -1 and r.signs["high52"] in (-1, 1)
    assert r.tier in (Tier.DESCRIPTIVE, Tier.EXPERIMENTAL, Tier.VERIFIED)


def test_invalid_configs():
    prep, ix = study_panel(True, n_sym=40, n=400)
    with pytest.raises(ValueError, match="T\\+2"):
        H.run_study(prep, ix, H.StudyConfig(rebalance=1))
    with pytest.raises(ValueError, match="empty"):
        H.run_study({}, ix)
    with pytest.raises(ValueError, match="too short"):
        H.run_study(prep, ix, H.StudyConfig())  # default 504-session holdout on 400 bars
    assert H._clean(float("nan")) is None


def test_scaled_rules_and_trim():
    r = H._scaled_rules(H.DEFAULT_RULES, 2.0)
    assert r.fee_per_side == 0.003 and r.sell_tax == 0.002 and r.slippage_tiers[0][1] == 0.002
    sig = pd.DataFrame(np.arange(40, dtype=float).reshape(2, 20))
    adv = sig.copy()
    t = H._trim_adv(sig, adv, 0.1)
    assert t.notna().sum(axis=1).tolist() == [16, 16]
