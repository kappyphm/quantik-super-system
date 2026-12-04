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
    out = regime.analyze_regime(pd.Series(r), "TEST", min_obs=500, refit_every=63,
                                n_init=3, n_iter=50)
    assert out["probability_kind"] == "filtered"
    assert sum(out["filtered_probabilities"].values()) == pytest.approx(1.0)
    assert out["current_state"] in ("BEAR", "BULL", "SIDEWAYS")
    assert len(out["recent_labels"]) == 20
    assert out["oos_loglik_per_obs"] is None or np.isfinite(out["oos_loglik_per_obs"])
    assert out["fit_end_index"] <= out["n_obs"]
    with pytest.raises(ValueError):
        regime.analyze_regime(pd.Series(r[:300]), "TEST", min_obs=500)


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
