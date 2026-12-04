"""Trial registry: every tested configuration is counted for DSR/PBO (§1, §3.5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass(slots=True)
class TrialRegistry:
    _series: dict[str, pd.Series] = field(default_factory=dict)
    _meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    _uncounted_series: list[str] = field(default_factory=list)

    def register(self, name: str, returns: pd.Series, meta: dict[str, Any] | None = None) -> None:
        """Register a trial with its per-period return series."""
        if name in self._series or name in self._uncounted_series:
            raise ValueError(f"trial {name!r} already registered")
        self._series[name] = returns.astype(float)
        self._meta[name] = dict(meta or {})

    def note(self, name: str, meta: dict[str, Any] | None = None) -> None:
        """Count a trial that has no return series (e.g. an IC test)."""
        if name in self._series or name in self._uncounted_series:
            raise ValueError(f"trial {name!r} already registered")
        self._uncounted_series.append(name)
        self._meta[name] = dict(meta or {})

    @property
    def n_trials(self) -> int:
        return len(self._series) + len(self._uncounted_series)

    def matrix(self) -> pd.DataFrame:
        return pd.DataFrame(self._series)

    def sharpe_variance(self, rows: pd.Index | None = None) -> float:
        """Cross-trial variance of per-period Sharpe ratios (ddof=1), optionally on a subset of periods."""
        m = self.matrix()
        if rows is not None:
            m = m.loc[m.index.intersection(rows)]
        sr = (m.mean() / m.std(ddof=1)).replace([np.inf, -np.inf], np.nan).dropna()
        return float(sr.var(ddof=1)) if len(sr) > 1 else 0.0

    def effective_n(self, threshold: float = 0.7) -> int:
        """Number of clusters when trials with |corr| > threshold to a cluster seed are merged."""
        m = self.matrix()
        extra = len(self._uncounted_series)
        if m.shape[1] == 0:
            return extra
        corr = m.corr().fillna(0.0).abs()
        seeds: list[str] = []
        for c in m.columns:
            if not any(corr.loc[s, c] > threshold for s in seeds):
                seeds.append(c)
        return len(seeds) + extra

    def to_records(self) -> list[dict[str, Any]]:
        names = [*self._series, *self._uncounted_series]
        return [{"name": n, "has_returns": n in self._series, "meta": self._meta[n]} for n in names]
