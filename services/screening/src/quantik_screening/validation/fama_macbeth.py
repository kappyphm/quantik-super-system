"""Fama-MacBeth cross-sectional regressions with Newey-West t-statistics (§3.2)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .stats import nw_t


@dataclass(frozen=True, slots=True)
class FamaMacBeth:
    lambdas: pd.DataFrame  # date x regressor (intercept excluded)
    mean: pd.Series
    t_plain: pd.Series
    t_nw: pd.Series
    n_dates: int


def fama_macbeth(
    fwd: pd.DataFrame,
    regressors: Mapping[str, pd.DataFrame],
    min_obs_extra: int = 20,
    lags: int | None = None,
) -> FamaMacBeth:
    """Per date OLS of forward return on regressor z-scores (+ intercept); then average the slopes."""
    names = list(regressors)
    k = len(names)
    rows: dict[pd.Timestamp, np.ndarray] = {}
    for d in fwd.index:
        cols = [regressors[n].loc[d] for n in names]
        x = pd.concat(cols, axis=1)
        y = fwd.loc[d]
        ok = x.notna().all(axis=1) & y.notna()
        if ok.sum() < k + 1 + min_obs_extra:
            continue
        xm = np.column_stack([np.ones(int(ok.sum())), x[ok].to_numpy(float)])
        beta, *_ = np.linalg.lstsq(xm, y[ok].to_numpy(float), rcond=None)
        rows[d] = beta[1:]
    lam = pd.DataFrame.from_dict(rows, orient="index", columns=names)
    n = len(lam)
    mean = lam.mean()
    t_plain = mean / (lam.std(ddof=1) / np.sqrt(n)) if n > 1 else mean * np.nan
    t_nw = pd.Series({c: nw_t(lam[c], lags, min_obs=2) for c in names})
    return FamaMacBeth(lam, mean, t_plain, t_nw, n)
