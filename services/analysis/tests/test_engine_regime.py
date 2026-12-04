import numpy as np
import pandas as pd
import pytest
from engine_synth import sim_gjr, sim_two_regime

from quantik_analysis import regime


@pytest.fixture(scope="module")
def two_regime():
    r, state = sim_two_regime(1500, seed=4)
    feats = regime.regime_features(pd.Series(r))
    state = state[regime.RV_WINDOW - 1 :]
    return r, feats, state


def test_hmm_recovers_two_regimes(two_regime):
    _, feats, state = two_regime
    x = feats.to_numpy()
    model = regime.fit_hmm(x, "TEST", n_init=10, n_iter=100)
    assert model.k == 2
    probs = regime.filter_probs(model, x)
    pred = probs.argmax(axis=1)  # trạng thái 0 = mean thấp nhất (chế độ thật 1)
    truth = 1 - state
    assert (pred == truth).mean() > 0.85
    stats_ = model.state_stats()
    assert stats_[0]["mean_return"] < stats_[1]["mean_return"]
    assert stats_[0]["return_std"] > stats_[1]["return_std"]
    assert model.transmat[0, 0] > 0.9 and model.transmat[1, 1] > 0.9
    assert model.labels == ("BEAR", "BULL")


def test_filtered_probs_have_no_lookahead(two_regime):
    _, feats, _ = two_regime
    x = feats.to_numpy()
    model = regime.fit_hmm(x[:800], "TEST", n_init=3, n_iter=50)
    full = regime.filter_probs(model, x)
    for cut in (100, 400, 900):
        part = regime.filter_probs(model, x[:cut])
        assert np.allclose(part, full[:cut], atol=1e-10)
    # đổi dữ liệu TƯƠNG LAI không đổi xác suất quá khứ
    x2 = x.copy()
    x2[600:] += 5.0
    assert np.allclose(regime.filter_probs(model, x2)[:600], full[:600], atol=1e-10)
    assert np.allclose(full.sum(axis=1), 1.0)


def test_analyze_regime_output(two_regime):
    r, _, _ = two_regime
    out = regime.analyze_regime(pd.Series(r), "TEST", min_obs=700, refit_every=300,
                                n_init=3, n_iter=50)
    assert out["probability_kind"] == "filtered"
    assert sum(out["filtered_probabilities"].values()) == pytest.approx(1.0)
    assert out["current_state"] in ("BEAR", "BULL", "SIDEWAYS")
    assert len(out["recent_labels"]) == 20
    assert out["oos_loglik_per_obs"] is None or np.isfinite(out["oos_loglik_per_obs"])
    assert out["fit_end_index"] <= out["n_obs"]
    assert out["n_refits"] == 3 and out["fallback"] is False
    short = regime.analyze_regime(pd.Series(r[:300]), "TEST", min_obs=500)
    assert short["fallback"] is True and short["fallback_reason"].startswith("HMM_NEEDS_500")


def test_analyze_regime_exact_fit_end_has_no_oos():
    r = pd.Series(sim_gjr(300, seed=2))
    n = len(regime.regime_features(r))
    out = regime.analyze_regime(r, "X", min_obs=n, refit_every=63, n_init=2, n_iter=30)
    assert out["oos_loglik_per_obs"] is None


def test_deterministic_fit(two_regime):
    _, feats, _ = two_regime
    x = feats.to_numpy()[:600]
    a = regime.fit_hmm(x, "SAME", n_init=3, n_iter=30)
    b = regime.fit_hmm(x, "SAME", n_init=3, n_iter=30)
    assert np.allclose(a.means, b.means) and a.bic == pytest.approx(b.bic)


def test_k3_requires_constraints_and_bic_margin(monkeypatch):
    # Dữ liệu 1 chế độ: không được chọn K=3 chỉ vì BIC nhỏ hơn chút
    r = np.random.default_rng(0).normal(0, 0.01, 700)
    model = regime.fit_hmm(regime.regime_features(pd.Series(r)).to_numpy(), "ONE", 3, 40)
    assert model.k in (2, 3)
    if model.k == 3:
        assert model.constraints_ok and model.bic < model.bic_by_k[2] - regime.BIC_MARGIN


def test_fit_failure_raises(monkeypatch):
    monkeypatch.setattr(regime, "_fit_k", lambda *a, **k: None)
    with pytest.raises(RuntimeError):
        regime.fit_hmm(np.random.default_rng(0).normal(size=(100, 2)), "X")


def test_index_regime_labels():
    idx = pd.bdate_range("2023-01-02", periods=80)

    def series(path):
        return pd.Series(path, index=idx)

    flat = np.full(80, 1000.0)
    assert regime.detect_index_regime(series(flat))["label"] == "NEUTRAL"
    up = 1000 * np.cumprod(np.full(80, 1.004))
    assert regime.detect_index_regime(series(up))["label"] == "BULL"
    down = 1000 * np.cumprod(np.full(80, 0.996))
    assert regime.detect_index_regime(series(down))["label"] == "BEAR"
    crash = flat.copy()
    crash[-1] = 960.0  # -4% trong 1 ngày
    assert regime.detect_index_regime(series(crash))["label"] == "CRISIS"
    weak = flat.copy()
    weak[-5:] = 985.0
    assert regime.detect_index_regime(series(weak))["label"] == "WEAK"
    crash5 = flat.copy()
    crash5[-1] = 910.0
    assert regime.detect_index_regime(series(crash5))["label"] == "CRISIS"
    assert regime.detect_index_regime(pd.Series(flat[:30], index=idx[:30]))["label"] == "UNKNOWN"
    # r1<-2% và r5<-5%
    two = flat.copy()
    two[-5:] = [1000, 990, 980, 970, 948]
    assert regime.detect_index_regime(series(two))["label"] == "CRISIS"


def test_expanding_refit_forward_vol_differs_by_state():
    r, _ = sim_two_regime(2200, seed=12)
    out = regime.analyze_regime(pd.Series(r), "FWD", min_obs=750, refit_every=360,
                                n_init=3, n_iter=60, fwd_horizon=5)
    assert out["n_refits"] == 5  # 750, 1110, 1470, 1830, 2190
    fv = out["forward_vol_test"]
    assert fv["status"] == "ok" and fv["significant"] and fv["kruskal_p"] < 0.01
    vols = {k: v["mean_forward_vol"] for k, v in fv["by_state"].items()}
    assert len(vols) == 2 and max(vols.values()) > 1.5 * min(vols.values())
    assert out["oos_loglik_per_obs"] is not None
    assert all(out["hungarian_aligned"]) or out["k_changed"]


def test_forward_vol_test_edge_cases():
    labels = np.array(["A"] * 100, dtype=object)
    res = regime.forward_vol_test(labels, np.random.default_rng(0).normal(0, 0.01, 100), 5)
    assert res["status"] == "insufficient_oos" and res["kruskal_p"] is None


def _model(means, covars=None):
    k = len(means)
    z = np.array(means, dtype=float)
    cov = covars if covars is not None else np.array([np.eye(2)] * k)
    return regime.RegimeModel(k, np.full(k, 1 / k), np.full((k, k), 1 / k), z, cov,
                              np.zeros(2), np.ones(2), 0.0, 0.0, {}, True,
                              np.full(k, 1 / k), np.full(k, 20.0))


def test_hungarian_alignment_matches_states_by_mean_and_vol():
    prev = _model([[-1.0, 2.0], [0.0, 0.0], [1.0, -2.0]])
    # lần refit mới: mean lợi suất đổi thứ tự (sắp theo r) nhưng đặc trưng vol vẫn ứng với trạng thái cũ
    new = _model([[-0.9, -1.9], [0.1, 0.1], [1.1, 2.1]])
    aligned, ok = regime.align_to_previous(new, prev)
    assert ok
    assert sorted(map(tuple, aligned.means.round(6))) == sorted(map(tuple, new.means.round(6)))
    perm_cost = np.linalg.norm(aligned.means - prev.means, axis=1)
    swapped = np.linalg.norm(new.means - prev.means, axis=1)
    assert perm_cost.sum() <= swapped.sum() + 1e-12
    other_k, ok2 = regime.align_to_previous(_model([[0.0, 0.0], [1.0, 1.0]]), prev)
    assert not ok2 and other_k.k == 2


def test_permute_model_consistency():
    m = _model([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0]])
    p = regime.permute_model(m, np.array([2, 0, 1]))
    assert np.allclose(p.means[:, 0], [2.0, 0.0, 1.0])
    assert p.transmat.shape == (3, 3) and np.allclose(p.transmat.sum(axis=1), 1)


def test_rule_based_fallback_states():
    up = pd.Series(np.full(80, 0.004))
    assert regime.rule_based_regime(up)["state"] == "BULL"
    dn = pd.Series(np.full(80, -0.004))
    assert regime.rule_based_regime(dn)["state"] == "BEAR"
    assert regime.rule_based_regime(pd.Series(np.zeros(80)))["state"] == "SIDEWAYS"
    assert regime.rule_based_regime(pd.Series(np.zeros(10)))["state"] == "UNKNOWN"
