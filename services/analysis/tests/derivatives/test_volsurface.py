import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis.derivatives import volsurface as vs
from quantik_analysis.derivatives.warrants import FixingSet, Warrant, mm_price

P = vs.SviParams(0.02, 0.1, -0.4, 0.02, 0.15)
T = 0.5


def test_params_validation_and_min_variance():
    with pytest.raises(ValueError):
        vs.SviParams(0.0, -1.0, 0.0, 0.0, 0.1)
    with pytest.raises(ValueError):
        vs.SviParams(0.0, 1.0, 1.0, 0.0, 0.1)
    with pytest.raises(ValueError):
        vs.SviParams(0.0, 1.0, 0.0, 0.0, 0.0)
    assert P.min_variance == pytest.approx(0.02 + 0.1 * 0.15 * math.sqrt(1 - 0.16))


@given(
    st.floats(0.0, 0.1),
    st.floats(0.01, 0.5),
    st.floats(-0.9, 0.9),
    st.floats(-0.3, 0.3),
    st.floats(0.02, 0.5),
)
def test_svi_minimum_is_min_variance(a, b, rho, m, sigma):
    p = vs.SviParams(a, b, rho, m, sigma)
    w = vs.svi_total_variance(np.linspace(-3, 3, 2001), p)
    assert w.min() >= p.min_variance - 1e-9


def test_durrleman_good_and_bad():
    assert vs.butterfly_min_g(P) > 0 and vs.is_butterfly_free(P)
    bad = vs.SviParams(0.0, 1.0, 0.95, 0.0, 0.01)
    assert vs.butterfly_min_g(bad) < 0 and not vs.is_butterfly_free(bad)
    neg = vs.SviParams(-0.5, 0.1, 0.0, 0.0, 0.1)  # w_min < 0
    assert not vs.is_butterfly_free(neg)
    assert (
        np.isneginf(vs.durrleman_g(np.array([0.0]), neg)[0])
        or vs.butterfly_min_g(neg) < 0
    )


def test_density_matches_g_sign():
    """g >= 0 <=> mat do rieng (butterfly) khong am: kiem tra bang sai phan cua gia call."""
    from quantik_analysis.derivatives.vanilla import black76_price

    def density_min(p):
        strikes = np.linspace(0.6, 1.7, 441)  # luoi strike deu
        ks = np.log(strikes)
        w = vs.svi_total_variance(ks, p)
        call = np.array(
            [
                black76_price(1.0, k, 1.0, math.sqrt(max(x, 1e-12)), 0.0)
                for k, x in zip(strikes, w, strict=True)
            ]
        )
        return np.diff(call, 2).min() / (np.diff(strikes)[0] ** 2)

    assert density_min(P) > -1e-9
    assert density_min(vs.SviParams(0.0, 1.0, 0.95, 0.0, 0.01)) < -1e-3


def test_fit_recovers_generated_svi_exactly():
    k = np.linspace(-0.4, 0.4, 15)
    w = vs.svi_total_variance(k, P)
    s = vs.fit_svi(k, w, T)
    grid = np.linspace(-1, 1, 41)
    assert s.total_variance(grid) == pytest.approx(
        vs.svi_total_variance(grid, P), abs=1e-7
    )
    assert s.rmse_vol < 1e-6 and s.n_points == 15 and s.butterfly_free
    assert s.implied_vol(0.0) == pytest.approx(
        math.sqrt(vs.svi_total_variance(0.0, P) / T)
    )


def test_fit_with_noise_stays_arbitrage_free():
    rng = np.random.default_rng(3)
    k = np.linspace(-0.4, 0.4, 12)
    iv = np.sqrt(vs.svi_total_variance(k, P) / T) + rng.normal(0, 0.003, 12)
    s = vs.fit_svi(k, iv**2 * T, T)
    assert s.rmse_vol < 0.01 and s.butterfly_free


def test_fit_enforces_butterfly_on_spiky_data():
    k = np.array([-0.3, -0.15, -0.05, 0.0, 0.05, 0.15, 0.3])
    iv = np.array([0.40, 0.25, 0.20, 0.45, 0.20, 0.25, 0.40])  # cai gai o ATM
    s = vs.fit_svi(k, iv**2 * T, T)
    assert vs.butterfly_min_g(s.params) > -1e-3
    assert s.params.min_variance > -1e-6


def test_reduced_fit_three_or_four_points():
    k = np.array([-0.2, 0.0, 0.15, 0.3])
    p = vs.SviParams(0.03, 0.12, -0.3, 0.0, 0.1)
    w = vs.svi_total_variance(k, p)
    s = vs.fit_svi(k, w, T)
    assert s.params.m == 0.0 and s.params.sigma == 0.1
    assert s.total_variance(k) == pytest.approx(w, abs=1e-6)
    s3 = vs.fit_svi(k[:3], w[:3], T)
    assert s3.n_points == 3


def test_fit_errors():
    with pytest.raises(vs.SviFitError):
        vs.fit_svi([0.0, 0.1], [0.04, 0.05], T)
    with pytest.raises(vs.SviFitError):
        vs.fit_svi([0.0, 0.1, 0.2], [0.04, -0.05, 0.05], T)
    with pytest.raises(vs.SviFitError):
        vs.fit_svi([0.0, 0.1, 0.2], [0.04, 0.05, 0.05], 0.0)
    with pytest.raises(vs.SviFitError):
        vs.fit_svi([0.0, 0.1, 0.2], [0.04, 0.05], T)


def _slice(t, scale=1.0):
    p = vs.SviParams(0.02 * scale, 0.1 * scale, -0.4, 0.02, 0.15)
    return vs.SviSlice(t, p)


def test_surface_interpolation_and_extrapolation():
    s1, s2 = _slice(0.25), _slice(1.0, 3.0)
    surf = vs.VolSurface((s1, s2))
    k = 0.05
    assert surf.total_variance(k, 0.25) == pytest.approx(float(s1.total_variance(k)))
    assert surf.total_variance(k, 1.0) == pytest.approx(float(s2.total_variance(k)))
    mid = 0.25 + 0.75 * 0.4
    assert surf.total_variance(k, mid) == pytest.approx(
        0.6 * float(s1.total_variance(k)) + 0.4 * float(s2.total_variance(k))
    )
    assert surf.total_variance(k, 0.125) == pytest.approx(
        float(s1.total_variance(k)) / 2
    )
    assert surf.total_variance(k, 2.0) == pytest.approx(float(s2.total_variance(k)) * 2)
    f, strike = 100.0, 100.0 * math.exp(k)
    assert surf.implied_vol(strike, 0.5, f) == pytest.approx(
        math.sqrt(surf.total_variance(k, 0.5) / 0.5)
    )
    assert surf.check().arbitrage_free
    with pytest.raises(ValueError):
        surf.total_variance(k, 0.0)


def test_surface_validation_and_flat():
    with pytest.raises(ValueError):
        vs.VolSurface(())
    with pytest.raises(ValueError):
        vs.VolSurface((_slice(1.0), _slice(0.5)))
    flat = [
        vs.SviSlice(t, vs.SviParams(0.09 * t, 0.0, 0.0, 0.0, 0.1))
        for t in (0.1, 0.5, 1.0)
    ]
    surf = vs.VolSurface(tuple(flat))
    for t in (0.05, 0.3, 0.7, 2.0):
        assert surf.implied_vol(90.0, t, 100.0) == pytest.approx(0.3)


def test_calendar_arbitrage_detected():
    surf = vs.VolSurface(
        (_slice(0.25, 3.0), _slice(1.0, 1.0))
    )  # ky dai co tong phuong sai thap hon
    rep = surf.check()
    assert not rep.arbitrage_free and rep.calendar_violations
    t_short, t_long, _k = rep.calendar_violations[0]
    assert (t_short, t_long) == (0.25, 1.0)
    bad_bf = vs.VolSurface((vs.SviSlice(0.5, vs.SviParams(0.0, 1.0, 0.95, 0.0, 0.01)),))
    assert not bad_bf.check().arbitrage_free and not bad_bf.check().calendar_violations


def _quotes(t, params, strikes=(80, 90, 95, 100, 105, 110, 120), f=100.0, scale=1.0):
    out = []
    for kk in strikes:
        k = math.log(kk / f)
        iv = math.sqrt(vs.svi_total_variance(k, params) * scale / t)
        out.append(vs.VolQuote(kk, t, f, iv))
    return out


def test_fit_surface_multiple_expiries_calendar_free():
    p1 = vs.SviParams(0.01, 0.08, -0.3, 0.0, 0.12)
    p2 = vs.SviParams(0.03, 0.12, -0.3, 0.0, 0.18)
    qs = (
        _quotes(0.25, p1) + _quotes(0.75, p2) + _quotes(0.5, p1)[:2]
    )  # ky han 0.5 chi 2 diem -> bo
    surf, skipped = vs.fit_surface(qs)
    assert skipped == [0.5] and [s.t for s in surf.slices] == [0.25, 0.75]
    assert surf.check().arbitrage_free
    assert surf.implied_vol(95, 0.25, 100) == pytest.approx(
        math.sqrt(vs.svi_total_variance(math.log(0.95), p1) / 0.25), abs=1e-4
    )


def test_fit_surface_repairs_calendar_crossing():
    p = vs.SviParams(0.02, 0.1, -0.4, 0.0, 0.15)
    # ky dai co IV thap hon ro ret -> phat calendar keo tong phuong sai len (khong vi pham)
    qs = _quotes(0.25, p) + _quotes(1.0, p, scale=0.3)
    surf, _ = vs.fit_surface(qs)
    worst = min(
        float(surf.slices[1].total_variance(k) - surf.slices[0].total_variance(k))
        for k in vs.K_GRID[::10]
    )
    assert worst > -1e-3


def test_fit_surface_errors():
    with pytest.raises(vs.SviFitError):
        vs.fit_surface([vs.VolQuote(100, 0.25, 100, 0.3)])
    with pytest.raises(vs.SviFitError):
        vs.fit_surface([vs.VolQuote(100, 0.25, 100, -0.3)] * 3)


def test_warrants_use_surface_vol():
    surf = vs.VolSurface((_slice(0.25), _slice(1.0, 3.0)))
    w = Warrant(100.0, 2.0)
    fx = FixingSet((0.23, 0.24, 0.245, 0.248, 0.25))
    iv = surf.implied_vol(100.0, 0.25, 100.0 * math.exp(0.05 * 0.25))
    a = mm_price(w, 100.0, surf, 0.05, 0.0, 0.25, fx)
    b = mm_price(w, 100.0, iv, 0.05, 0.0, 0.25, fx)
    assert a == pytest.approx(b, rel=1e-12)
