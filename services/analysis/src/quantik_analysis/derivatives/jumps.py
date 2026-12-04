"""Merton jump-diffusion (quyen chon chau Au) bang chuoi Poisson cat theo sai so."""

from __future__ import annotations

import math

from .vanilla import black76_price


def merton_price_forward(
    forward: float,
    strike: float,
    t: float,
    rate: float,
    vol: float,
    intensity: float,
    jump_mean: float,
    jump_vol: float,
    is_call: bool = True,
    tol: float = 1e-13,
    max_terms: int = 1000,
) -> float:
    """Gia Merton theo forward (khong nhay) ``forward`` = S e^{(r-q)T}.

    Nhay log ~ N(jump_mean, jump_vol^2); bu drift rui ro trung tinh bang k = e^{m+d^2/2}-1.
    Chuoi duoc cat khi CA khối luong Poisson va khối luong da nghieng do (theo so do forward,
    ``lambda(1+k)T``) deu >= 1 - tol, de khong bo sot duoi nhay duong lon.
    """
    if intensity < 0 or jump_vol < 0 or vol < 0 or t < 0:
        raise ValueError("tham so khong duoc am")
    log_one_plus_k = jump_mean + 0.5 * jump_vol**2
    mean_count = intensity * t
    if mean_count == 0:
        return black76_price(forward, strike, t, vol, rate, is_call)
    k = math.expm1(log_one_plus_k)
    base_forward = forward * math.exp(-mean_count * k)
    tilted = mean_count * math.exp(log_one_plus_k)
    w = math.exp(-mean_count)
    w_tilt = math.exp(-tilted)
    total = mass = mass_tilt = 0.0
    for n in range(max_terms):
        cond_forward = base_forward * math.exp(n * log_one_plus_k)
        total_var = vol * vol * t + n * jump_vol**2
        # Black-76 voi tong do lech chuan sqrt(total_var) <-> vol_eff * sqrt(t)
        vol_eff = math.sqrt(total_var / t) if t > 0 else 0.0
        total += w * black76_price(cond_forward, strike, t, vol_eff, rate, is_call)
        mass += w
        mass_tilt += w_tilt
        if mass >= 1.0 - tol and mass_tilt >= 1.0 - tol:
            return total
        w *= mean_count / (n + 1)
        w_tilt *= tilted / (n + 1)
    raise RuntimeError(
        "chuoi Merton khong hoi tu trong max_terms; tang max_terms hoac kiem tra tham so"
    )


def merton_price(
    spot: float,
    strike: float,
    t: float,
    vol: float,
    rate: float,
    div_yield: float,
    intensity: float,
    jump_mean: float,
    jump_vol: float,
    is_call: bool = True,
    tol: float = 1e-13,
) -> float:
    """Merton jump-diffusion voi spot, lai suat, ty suat co tuc."""
    fwd = spot * math.exp((rate - div_yield) * t)
    return merton_price_forward(
        fwd, strike, t, rate, vol, intensity, jump_mean, jump_vol, is_call, tol
    )
