from types import MappingProxyType

import numpy as np
import pytest
from engine_synth import sim_gjr

from quantik_analysis import volatility as vol


def test_garch_recovers_gjr_t_parameters():
    # Thật: omega .02 (%^2), alpha .05, gamma .08, beta .87 (persistence .96), nu 6, mu .05%
    r = sim_gjr(8000, seed=11)
    model, last_var = vol.fit_gjr_garch(r)
    assert model.kind == "gjr_garch_t" and model.fallback_reason is None
    assert model.persistence == pytest.approx(0.96, abs=0.03)
    assert model.beta == pytest.approx(0.87, abs=0.06)
    assert model.alpha == pytest.approx(0.05, abs=0.04)
    assert model.gamma == pytest.approx(0.08, abs=0.05)
    assert model.alpha + model.gamma > model.alpha  # bất đối xứng đòn bẩy
    assert model.nu == pytest.approx(6.0, abs=2.0)
    assert model.mu == pytest.approx(0.0005, abs=0.0004)
    assert model.persistence < 1 and last_var > 0
    assert model.to_dict()["nu"] == pytest.approx(model.nu)


def test_ewma_fallback_on_bad_input():
    model, last = vol.fit_gjr_garch(np.array([0.0, 0.0, 0.0]))
    assert model.kind == "ewma" and model.persistence == 1.0
    assert model.fallback_reason
    assert model.to_dict()["nu"] is None
    assert last > 0
    assert vol.ewma_variance(np.array([])).size == 0
    # Hồi quy EWMA
    nxt = model.next_variance(1e-4, 0.01)
    assert nxt == pytest.approx(0.94 * 1e-4 + 0.06 * 1e-4)


def test_unstable_fit_falls_back(monkeypatch):
    class Res:
        convergence_flag = 0
        params = MappingProxyType({"mu": 0.0, "omega": 0.1, "alpha[1]": 0.5, "gamma[1]": 0.0,
                                   "beta[1]": 0.6, "nu": 6.0})
        conditional_volatility = np.ones(5)

    class AM:
        def fit(self, **_):
            return Res()

    monkeypatch.setattr(vol, "arch_model", lambda *a, **k: AM())
    model, _ = vol.fit_gjr_garch(np.zeros(50) + 0.001)
    assert model.kind == "ewma" and model.fallback_reason == "UNSTABLE_OR_NOT_CONVERGED"


def test_rolling_garch_shapes_and_oos_alignment():
    r = sim_gjr(600, seed=5)
    rv = vol.rolling_garch(r, window=400, min_train=250, refit_every=50)
    assert np.isnan(rv.sigma[:250]).all() and np.isfinite(rv.sigma[250:]).all()
    assert rv.n_fits == len(range(250, 601, 50))
    z = rv.std_residuals(r)
    assert len(z) == 350 and abs(np.std(z) - 1) < 0.25
    assert rv.final_var > 0 and rv.final_model.kind in ("gjr_garch_t", "ewma")
    with pytest.raises(ValueError):
        vol.rolling_garch(r[:100], min_train=250)


def test_rolling_sigma_uses_no_future_data():
    r = sim_gjr(500, seed=9)
    full = vol.rolling_garch(r, window=400, min_train=250, refit_every=25)
    cut = vol.rolling_garch(r[:400], window=400, min_train=250, refit_every=25)
    assert np.allclose(full.sigma[250:400], cut.sigma[250:400])


def test_horizon_variance():
    v = vol.horizon_variance(np.array([1.0]), 0.0, 1.0, 5)
    assert v[0] == pytest.approx(5.0)
    v2 = vol.horizon_variance(np.array([1.0]), 0.5, 0.5, 3)  # 1 + 1 + 1
    assert v2[0] == pytest.approx(3.0)
