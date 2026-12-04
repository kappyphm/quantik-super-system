from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from quantik_screening.market_rules import DEFAULT_RULES, MarketRules
from quantik_screening.validation import bootstrap as B
from quantik_screening.validation import dsr as D
from quantik_screening.validation import gates as G
from quantik_screening.validation import pbo as P
from quantik_screening.validation import portfolio as PF
from quantik_screening.validation import splits as SP
from quantik_screening.validation import stats as S
from quantik_screening.validation.fama_macbeth import fama_macbeth
from quantik_screening.validation.registry import TrialRegistry


def panel(seed=0, t=320, n=90, drift=0.0004, vol=0.02):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=t)
    ret = rng.normal(drift, vol, (t, n))
    close = pd.DataFrame(100 * np.cumprod(1 + ret, axis=0), index=idx, columns=[f"X{i}" for i in range(n)])
    return rng, close


# ---------------------------------------------------------------- Newey-West, IC
def test_nw_t_hand_value():
    x = np.array([1.0, 3.0, 2.0, 4.0])
    # mean 2.5; gamma0 = 1.25; gamma1 = -0.4375; bartlett w = 0.5
    # long-run var = 1.25 + 2*0.5*(-0.4375) = 0.8125 ; var(mean) = 0.8125/4
    expected = 2.5 / np.sqrt(0.8125 / 4)
    assert S.nw_t(x, lags=1, min_obs=2) == pytest.approx(expected)
    assert S.nw_t(x, lags=0, min_obs=2) == pytest.approx(2.5 / np.sqrt(1.25 / 4))
    assert np.isnan(S.nw_t(x))  # fewer than min_obs
    assert np.isnan(S.nw_t(np.ones(30)))  # zero variance


def test_nw_lags_formula():
    assert S.nw_lags(100) == 4
    assert S.nw_lags(1000) == int(np.floor(4 * 10 ** (2 / 9)))
    assert S.nw_lags(0) == int(np.floor(4 * 0.01 ** (2 / 9)))


def test_ic_detects_planted_signal_and_not_noise():
    rng, close = panel(1)
    fwd = S.forward_returns(close, 5, 1)
    noise = pd.DataFrame(rng.normal(size=close.shape), index=close.index, columns=close.columns)
    planted = fwd.rank(axis=1) + 40 * noise  # strong, noisy
    ic = S.ic_series(planted, fwd)
    sm = S.ic_summary(ic)
    assert sm.mean > 0.2 and sm.nw_t > 10 and sm.hit > 0.9 and sm.icir > 1
    assert sm.t_ic == pytest.approx(sm.icir * np.sqrt(sm.n))
    nz = S.ic_summary(S.ic_series(noise, fwd))
    assert abs(nz.nw_t) < 3 and abs(nz.mean) < 0.03
    neg = S.ic_summary(S.ic_series(-planted, fwd))
    assert neg.mean < -0.2


def test_ic_series_matches_scipy_spearman_and_min_n():
    rng = np.random.default_rng(2)
    f = pd.DataFrame(rng.normal(size=(3, 40)))
    r = pd.DataFrame(rng.normal(size=(3, 40)))
    ic = S.ic_series(f, r, min_n=30)
    for i in range(3):
        assert ic.iloc[i] == pytest.approx(sps.spearmanr(f.iloc[i], r.iloc[i]).statistic)
    assert S.ic_series(f.iloc[:, :20], r.iloc[:, :20], min_n=30).isna().all()
    assert np.isnan(S.ic_summary(pd.Series([0.1])).mean)
    assert np.isnan(S.ic_summary(pd.Series([0.1, 0.1, 0.1])).icir)


def test_forward_returns_alignment():
    c = pd.DataFrame({"a": [1.0, 2.0, 4.0, 8.0, 16.0]})
    f = S.forward_returns(c, horizon=2, lag=1)
    assert f["a"].iloc[0] == pytest.approx(8.0 / 2.0 - 1)  # entry t+1 close 2, exit t+3 close 8
    assert f["a"].iloc[-2:].isna().all()


# ---------------------------------------------------------------- Fama-MacBeth
def test_fama_macbeth_recovers_lambdas():
    rng = np.random.default_rng(3)
    t, n = 120, 150
    idx = pd.bdate_range("2020-01-01", periods=t)
    x1 = pd.DataFrame(rng.normal(size=(t, n)), index=idx)
    x2 = pd.DataFrame(rng.normal(size=(t, n)), index=idx)
    y = 0.01 * x1 - 0.005 * x2 + pd.DataFrame(rng.normal(0, 0.02, (t, n)), index=idx)
    fm = fama_macbeth(y, {"x1": x1, "x2": x2})
    assert fm.n_dates == t
    assert fm.mean["x1"] == pytest.approx(0.01, abs=0.002)
    assert fm.mean["x2"] == pytest.approx(-0.005, abs=0.002)
    assert fm.t_plain["x1"] > 5 and fm.t_nw["x1"] > 4 and fm.t_nw["x2"] < -2
    sparse = fama_macbeth(y.iloc[:, :10], {"x1": x1.iloc[:, :10]})
    assert sparse.n_dates == 0


# ---------------------------------------------------------------- DSR
def test_expected_max_sharpe_hand_value():
    # N=10, V=0.01: 0.1 * (0.4228*Phi^-1(0.9) + 0.5772*Phi^-1(1-1/(10e)))
    expected = 0.1 * ((1 - D.EULER_GAMMA) * 1.2815515655 + D.EULER_GAMMA * sps.norm.ppf(1 - 1 / (10 * np.e)))
    assert D.expected_max_sharpe(0.01, 10) == pytest.approx(expected)
    assert D.expected_max_sharpe(0.01, 10) == pytest.approx(0.1574, abs=2e-4)
    assert D.expected_max_sharpe(0.01, 1) == 0.0
    assert D.expected_max_sharpe(0.0, 50) == 0.0
    assert D.expected_max_sharpe(0.01, 200) > D.expected_max_sharpe(0.01, 10)


def test_probabilistic_sharpe_hand_value():
    # SR=0.1, T=251, skew 0, kurt 3, SR*=0: z = 0.1*sqrt(250)/sqrt(1+0.5*0.01) = 1.5772
    z = 0.1 * np.sqrt(250) / np.sqrt(1.005)
    assert z == pytest.approx(1.5772, abs=1e-3)
    assert D.probabilistic_sharpe(0.1, 0.0, 251, 0.0, 3.0) == pytest.approx(0.9427, abs=5e-4)
    assert np.isnan(D.probabilistic_sharpe(0.1, 0.0, 1, 0.0, 3.0))
    assert np.isnan(D.probabilistic_sharpe(5.0, 0.0, 100, 10.0, 3.0))  # non-positive denominator


def test_deflated_sharpe_matches_formula_and_deflates():
    rng = np.random.default_rng(4)
    r = rng.normal(0.002, 0.01, 500)
    sr = r.mean() / r.std(ddof=1)
    sk, ku = sps.skew(r), sps.kurtosis(r, fisher=False)
    star = D.expected_max_sharpe(0.0004, 50)
    manual = sps.norm.cdf((sr - star) * np.sqrt(499) / np.sqrt(1 - sk * sr + (ku - 1) / 4 * sr**2))
    assert D.deflated_sharpe(r, 0.0004, 50) == pytest.approx(manual)
    assert D.deflated_sharpe(r, 0.0004, 1) > D.deflated_sharpe(r, 0.0004, 500)
    assert np.isnan(D.sharpe(np.ones(5)))


# ---------------------------------------------------------------- PBO
def test_pbo_random_strategies_about_half():
    rng = np.random.default_rng(5)
    m = rng.normal(0, 0.01, (800, 20))
    res = P.pbo_cscv(m, s=16)
    assert res.n_combinations == 12870
    assert 0.35 < res.pbo < 0.65


def test_pbo_planted_signal_near_zero():
    rng = np.random.default_rng(6)
    m = rng.normal(0, 0.01, (800, 20))
    m[:, 0] += 0.004  # persistent edge: Sharpe ~0.4 per period vs noise
    res = P.pbo_cscv(m, s=16)
    assert res.pbo < 0.05


def test_pbo_sampling_and_validation():
    rng = np.random.default_rng(7)
    m = rng.normal(size=(100, 5))
    res = P.pbo_cscv(m, s=8, max_combinations=20, seed=1)
    assert res.n_combinations == 20 and len(res.logits) == 20
    with pytest.raises(ValueError, match="N >= 2"):
        P.pbo_cscv(m[:, :1])
    with pytest.raises(ValueError, match="even"):
        P.pbo_cscv(m, s=7)
    with pytest.raises(ValueError, match="enough"):
        P.pbo_cscv(m[:10], s=16)
    const = np.zeros((64, 3))
    assert 0.0 <= P.pbo_cscv(const, s=8).pbo <= 1.0


# ---------------------------------------------------------------- splits
def test_purged_kfold_purges_and_embargoes():
    folds = list(SP.purged_kfold(100, k=5, horizon=3, embargo=2))
    assert len(folds) == 5
    train, test = folds[1]
    assert test.tolist() == list(range(20, 40))
    assert not set(train) & set(range(17, 42))  # label overlap [17,20) and embargo [40,42) removed
    assert 16 in train and 42 in train
    for tr, te in folds:
        assert not set(tr) & set(te)
    default_emb = list(SP.purged_kfold(200, k=4, horizon=5))
    tr, te = default_emb[1]
    assert te[-1] + 5 not in tr and te[-1] + 6 in tr  # embargo = max(h, 1% n)=5
    with pytest.raises(ValueError):
        list(SP.purged_kfold(3, k=5))


def test_walk_forward_expanding():
    folds = list(SP.walk_forward(100, min_train=40, test_size=20, horizon=2))
    assert len(folds) == 3
    (tr0, te0), (tr1, te1), _ = folds
    assert tr0.tolist() == list(range(38)) and te0.tolist() == list(range(40, 60))
    assert len(tr1) > len(tr0) and te1[0] == 60
    assert all(tr[-1] < te[0] for tr, te in folds)
    stepped = list(SP.walk_forward(100, 40, 10, step=30))
    assert [te[0] for _, te in stepped] == [40, 70]
    with pytest.raises(ValueError):
        list(SP.walk_forward(10, 0, 1))


# ---------------------------------------------------------------- bootstrap
def test_stationary_bootstrap():
    rng = np.random.default_rng(8)
    idx = B.stationary_indices(5000, 10.0, rng)
    assert idx.min() >= 0 and idx.max() < 5000 and len(idx) == 5000
    runs = 1 + (np.diff(idx) != 1).sum() - ((idx[1:] == 0) & (idx[:-1] == 4999)).sum()
    assert 5000 / runs == pytest.approx(10.0, rel=0.25)
    x = np.random.default_rng(9).normal(0.5, 1.0, 400)
    lo, hi, mean = B.bootstrap_mean_ci(x, n_boot=500, seed=1)
    assert lo < 0.5 < hi and lo > 0 and mean == pytest.approx(x.mean())
    x2 = np.random.default_rng(10).normal(0, 1, 400)
    lo2, hi2, _ = B.bootstrap_mean_ci(x2, n_boot=500, seed=1, mean_block=5)
    assert lo2 < x2.mean() < hi2 and 0.1 < hi2 - lo2 < 0.4
    assert B.bootstrap_mean_ci(x, n_boot=50, seed=3) == B.bootstrap_mean_ci(x, n_boot=50, seed=3)
    with pytest.raises(ValueError):
        B.bootstrap_mean_ci(np.array([1.0]))


# ---------------------------------------------------------------- registry
def test_registry_counts_and_stats():
    rng = np.random.default_rng(11)
    reg = TrialRegistry()
    base = pd.Series(rng.normal(0.001, 0.01, 200))
    reg.register("a", base)
    reg.register("a_copy", base * 1.0 + 0.0001 * rng.normal(size=200))
    reg.register("b", pd.Series(rng.normal(0, 0.01, 200)), {"k": 1})
    reg.note("ic_test_1")
    assert reg.n_trials == 4
    assert reg.sharpe_variance() > 0
    assert reg.effective_n(0.7) == 3  # a ~ a_copy merged, + b + noted
    assert reg.matrix().shape == (200, 3)
    recs = reg.to_records()
    assert [r["name"] for r in recs] == ["a", "a_copy", "b", "ic_test_1"]
    with pytest.raises(ValueError):
        reg.register("a", base)
    with pytest.raises(ValueError):
        reg.note("ic_test_1")
    empty = TrialRegistry()
    assert empty.effective_n() == 0 and empty.sharpe_variance() == 0.0
    empty.note("x")
    assert empty.effective_n() == 1


# ---------------------------------------------------------------- portfolios
def planted_signal(close, noise_scale=0.5, seed=0):
    rng = np.random.default_rng(seed)
    fwd = S.forward_returns(close, 5, 1)
    z = fwd.sub(fwd.mean(axis=1), axis=0).div(fwd.std(axis=1), axis=0)
    return z + noise_scale * pd.DataFrame(rng.normal(size=close.shape), index=close.index, columns=close.columns)


def flags(close, val=False):
    return pd.DataFrame(val, index=close.index, columns=close.columns)


def test_quantiles_monotone_for_planted_signal_and_costs_bite():
    _, close = panel(12)
    sig = planted_signal(close)
    adv = pd.DataFrame(1e10, index=close.index, columns=close.columns)
    res = PF.quantile_portfolios(sig, close, flags(close), flags(close), adv)
    assert res.rho > 0.9
    assert res.gross[5].mean() > res.gross[1].mean() + 0.01
    assert (res.net[5] < res.gross[5]).all()
    assert (res.turnover[5] > 0).all()
    assert res.net.shape[1] == 5 and len(res.universe_net) == len(res.net)
    free = MarketRules(fee_per_side=0.0, sell_tax=0.0, slippage_tiers=((0.0, 0.0),))
    cfg = PF.BacktestConfig(rules=free)
    zero = PF.quantile_portfolios(sig, close, flags(close), flags(close), adv, cfg)
    pd.testing.assert_frame_equal(zero.net, zero.gross)
    assert DEFAULT_RULES.settlement_sessions == 2


def test_no_entry_on_ceiling_locked_day():
    _, close = panel(13)
    sig = planted_signal(close)
    adv = pd.DataFrame(1e10, index=close.index, columns=close.columns)
    res = PF.quantile_portfolios(sig, close, flags(close, True), flags(close), adv)
    assert (res.net == 0).all().all() and (res.turnover == 0).all().all()
    assert (res.universe_net == 0).all()


def test_settlement_enforced_and_no_periods():
    _, close = panel(14, t=60, n=40)
    sig = planted_signal(close)
    adv = pd.DataFrame(1e10, index=close.index, columns=close.columns)
    with pytest.raises(ValueError, match="T\\+2"):
        PF.quantile_portfolios(sig, close, flags(close), flags(close), adv, PF.BacktestConfig(hold=1))
    with pytest.raises(ValueError, match="no valid"):
        PF.quantile_portfolios(sig * np.nan, close, flags(close), flags(close), adv)


def test_floor_locked_exit_is_delayed():
    fl = np.zeros((10, 2), dtype=bool)
    fl[5, 0] = fl[6, 0] = True
    assert PF._exit_index(fl, 5, 5).tolist() == [7, 5]
    assert PF._exit_index(fl, 5, 1).tolist() == [6, 5]
    assert PF._exit_index(fl, 20, 5).tolist() == [9, 9]  # clipped at data end


def test_floor_lock_hurts_exit_return():
    _, close = panel(15, t=120, n=40)
    sig = planted_signal(close)
    adv = pd.DataFrame(1e10, index=close.index, columns=close.columns)
    base = PF.quantile_portfolios(sig, close, flags(close), flags(close), adv)
    floor = flags(close, True)  # every exit is delayed by the max
    delayed = PF.quantile_portfolios(sig, close, flags(close), floor, adv)
    assert not np.allclose(base.gross.to_numpy(), delayed.gross.to_numpy())


def test_perf_stats():
    p = PF.perf_stats(pd.Series([0.01] * 52), 52.0)
    assert p.ann_return == pytest.approx(1.01**52 - 1) and p.max_dd == 0.0 and p.hit_rate == 1.0
    assert np.isnan(p.sharpe)  # zero variance
    q = PF.perf_stats(pd.Series([0.1, -0.2, 0.1, 0.05]), 52.0)
    assert q.max_dd == pytest.approx(-0.2) and q.n == 4 and q.sharpe == q.sharpe
    assert np.isnan(PF.perf_stats(pd.Series([0.1]), 52.0).ann_return)


# ---------------------------------------------------------------- gates
GOOD = G.GateInputs(
    is_composite=True, nw_t=3.5, mean_ic_21=0.03, icir_monthly=0.4, top_quintile_excess_ew=0.05,
    top_quintile_excess_index=0.01, oos_sharpe=0.8, is_sharpe=1.0, dsr=0.97, pbo=0.1, quantile_rho=0.9,
    turnover_monthly=0.6, max_dd=-0.3, index_max_dd=-0.35,
)


def test_gates_verified():
    r = G.evaluate_gates(GOOD)
    assert r.tier is G.Tier.VERIFIED and not r.failed and not r.unavailable


def test_gates_experimental_when_signal_passes_but_dsr_fails():
    r = G.evaluate_gates(replace(GOOD, dsr=0.2))
    assert r.tier is G.Tier.EXPERIMENTAL and r.failed == ("dsr",)


def test_gates_descriptive_and_thresholds():
    assert G.evaluate_gates(G.GateInputs()).tier is G.Tier.DESCRIPTIVE
    weak = replace(GOOD, nw_t=2.5)
    assert G.evaluate_gates(weak).results["nw_t"] is False  # composite needs 3.0
    assert G.evaluate_gates(weak).tier is G.Tier.DESCRIPTIVE
    assert G.evaluate_gates(replace(weak, is_composite=False)).results["nw_t"] is True  # single needs 2.0
    bad = G.evaluate_gates(
        replace(GOOD, pbo=0.5, turnover_monthly=2.0, max_dd=-0.6, oos_sharpe=0.1, quantile_rho=0.2)
    )
    assert set(bad.failed) == {"pbo", "turnover", "max_drawdown", "oos_sharpe", "quantile_monotonic"}
    nan = G.evaluate_gates(replace(GOOD, dsr=float("nan")))
    assert "dsr" in nan.unavailable and nan.tier is G.Tier.EXPERIMENTAL


def test_top_n_portfolio_and_subset_sharpe_variance():
    _, close = panel(16, t=200, n=60)
    sig = planted_signal(close)
    adv = pd.DataFrame(1e10, index=close.index, columns=close.columns)
    res = PF.quantile_portfolios(sig, close, flags(close), flags(close), adv, PF.BacktestConfig(top_n=10))
    assert res.topn_net is not None and len(res.topn_net) == len(res.net)
    assert res.topn_gross.mean() > res.universe_net.mean()
    assert res.topn_net.mean() < res.topn_gross.mean()
    none = PF.quantile_portfolios(sig, close, flags(close), flags(close), adv)
    assert none.topn_net is None
    rng = np.random.default_rng(3)
    reg = TrialRegistry()
    for k in range(4):
        reg.register(f"t{k}", pd.Series(rng.normal(0, 0.01, 100)))
    assert reg.sharpe_variance(pd.RangeIndex(50)) != reg.sharpe_variance()
