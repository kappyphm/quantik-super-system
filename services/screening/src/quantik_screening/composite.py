"""Composite construction (methodology-spec.md §4).

Per date: winsorize 1/99 -> rank-gauss -> optional sector neutralisation ->
signed, weighted sum. Default signs follow the research evidence: risk-filter
direction (-ivol63, -amihud63, -max5, -ceil_freq63, +high52).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

DEFAULT_SIGNS: dict[str, int] = {
    "ivol63": -1,
    "amihud63": -1,
    "max5": -1,
    "ceil_freq63": -1,
    "high52": +1,
}


@dataclass(frozen=True, slots=True)
class CompositeConfig:
    signs: Mapping[str, int] = field(default_factory=lambda: dict(DEFAULT_SIGNS))
    weighting: str = "ew"  # "ew" or "ic"
    neutralize_sector: bool = False
    weight_cap: float = 0.40
    corr_threshold: float | None = 0.7
    max_missing: int = 2
    ic_t0: float = 36.0  # shrinkage lambda = T / (T + T0), T in months
    winsor_lo: float = 0.01
    winsor_hi: float = 0.99
    min_sector_size: int = 3


def winsorize(s: pd.Series, lo: float = 0.01, hi: float = 0.99) -> pd.Series:
    x = s.astype(float).replace([np.inf, -np.inf], np.nan)
    if x.notna().sum() == 0:
        return x
    a, b = x.quantile(lo), x.quantile(hi)
    return x.clip(a, b)


def rank_gauss(s: pd.Series) -> pd.Series:
    """Rank -> uniform -> inverse normal. NaN stays NaN. Monotone in the input."""
    x = s.astype(float).replace([np.inf, -np.inf], np.nan)
    n = int(x.notna().sum())
    if n == 0:
        return x
    r = x.rank(method="average")
    return pd.Series(stats.norm.ppf((r - 0.5) / n), index=s.index)


def cross_section_z(raw: pd.DataFrame, cfg: CompositeConfig | None = None) -> pd.DataFrame:
    """Rows: symbols; columns: factors. Winsorize then rank-gauss per column."""
    cfg = cfg or CompositeConfig()
    return raw.apply(lambda c: rank_gauss(winsorize(c, cfg.winsor_lo, cfg.winsor_hi)))


def neutralize_sector(z: pd.DataFrame, sectors: pd.Series, min_size: int = 3) -> pd.DataFrame:
    """Demean each factor within sector; sectors smaller than ``min_size`` or unknown are left as is."""
    sec = sectors.reindex(z.index)
    out = z.copy()
    if sec.notna().sum() == 0:
        return out
    size = sec.map(sec.value_counts())
    ok = sec.notna() & (size >= min_size)
    means = z.groupby(sec).transform("mean")
    out.loc[ok] = (z - means).loc[ok]
    return out


def equal_weights(names: list[str]) -> pd.Series:
    return pd.Series(1.0 / len(names), index=names)


def cap_weights(w: pd.Series, cap: float) -> pd.Series:
    """Cap weights at ``cap`` (sum stays 1) by iterative redistribution; infeasible caps give equal weights."""
    w = w.astype(float).clip(lower=0.0)
    total = w.sum()
    if total <= 0 or cap * len(w) < 1.0 - 1e-12:
        return pd.Series(1.0 / len(w), index=w.index)
    w = w / total
    for _ in range(len(w) + 1):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap - 1e-12)
        if not free.any() or w[free].sum() <= 0:
            break
        w[free] += excess * w[free] / w[free].sum()
    return w


def ic_weights(ic_history: pd.DataFrame, t0: float = 36.0, cap: float = 0.40) -> pd.Series:
    """Shrunk IC weights: w = lam*w_IC + (1-lam)/K, lam = T/(T+T0), then capped.

    ``ic_history`` holds monthly rank IC of the *signed* factors (date x factor).
    """
    k = ic_history.shape[1]
    t = int(ic_history.dropna(how="all").shape[0])
    pos = ic_history.mean().clip(lower=0.0).fillna(0.0)
    w_ic = pos / pos.sum() if pos.sum() > 0 else pd.Series(1.0 / k, index=pos.index)
    lam = t / (t + t0)
    return cap_weights(lam * w_ic + (1.0 - lam) / k, cap)


def merge_correlated(
    z: pd.DataFrame, threshold: float
) -> tuple[pd.DataFrame, list[list[str]]]:
    """Merge factors with |corr| > threshold (vs. the cluster seed) into their first principal component.

    ``z`` must be signed so that larger is better; members are sign-aligned to the seed.
    """
    corr = z.corr().fillna(0.0)
    clusters: list[list[str]] = []
    for c in z.columns:
        for cl in clusters:
            if abs(corr.loc[cl[0], c]) > threshold:
                cl.append(c)
                break
        else:
            clusters.append([c])
    cols: dict[str, pd.Series] = {}
    for cl in clusters:
        if len(cl) == 1:
            cols[cl[0]] = z[cl[0]]
            continue
        seed = cl[0]
        aligned = pd.concat(
            [z[c] * (1.0 if corr.loc[seed, c] >= 0 else -1.0) for c in cl], axis=1
        ).fillna(0.0)
        x = aligned.to_numpy()
        x = x - x.mean(axis=0)
        _, _, vt = np.linalg.svd(x, full_matrices=False)
        load = vt[0] if vt[0].sum() >= 0 else -vt[0]
        pc = x @ load
        sd = pc.std()
        cols["+".join(cl)] = pd.Series(pc / sd if sd > 0 else pc, index=z.index)
    return pd.DataFrame(cols), clusters


def build_composite(
    z: pd.DataFrame,
    cfg: CompositeConfig | None = None,
    ic_history: pd.DataFrame | None = None,
    sectors: pd.Series | None = None,
) -> tuple[pd.Series, pd.Series]:
    """Composite score per symbol and the effective weights used (by merged column).

    ``z`` is the per-factor cross-sectional z (unsigned). Symbols missing more than
    ``max_missing`` of the configured factors get NaN; other gaps count as 0.
    """
    cfg = cfg or CompositeConfig()
    names = [n for n in cfg.signs if n in z.columns]
    if not names:
        raise ValueError("no configured factor present in z")
    sz = z[names] * pd.Series({n: cfg.signs[n] for n in names})
    if cfg.neutralize_sector and sectors is not None:
        sz = neutralize_sector(sz, sectors, cfg.min_sector_size)
    missing = sz.isna().sum(axis=1)
    sz = sz.fillna(0.0)
    if cfg.weighting == "ic" and ic_history is not None:
        w = ic_weights(ic_history[names], cfg.ic_t0, cfg.weight_cap)
    elif cfg.weighting in ("ew", "ic"):
        w = equal_weights(names)
    else:
        raise ValueError(f"unknown weighting {cfg.weighting!r}")
    if cfg.corr_threshold is not None and len(names) > 1 and len(sz) > 2:
        merged, clusters = merge_correlated(sz, cfg.corr_threshold)
        wm = pd.Series({"+".join(cl): w[cl].sum() for cl in clusters})
        wm = cap_weights(wm, cfg.weight_cap) if len(wm) > 1 else wm
        sz, w = merged, wm
    else:
        w = cap_weights(w, cfg.weight_cap)
    score = (sz * w).sum(axis=1)
    score[missing > cfg.max_missing] = np.nan
    return score, w
