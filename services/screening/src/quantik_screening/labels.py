"""'Khoe' (strong stock) and 'Hidden gem' labels (methodology-spec.md §2.2-2.3).

Only the OHLCV-computable parts are implemented. The fundamental quality screen
(ROE, CFO, leverage) of the gem definition and share-turnover (no shares
outstanding) are not available: abnormal volume (AV) is the attention proxy and
the missing quality screen is reported as ``QUALITY_SCREEN_NOT_AVAILABLE``.
Layer: DESCRIPTIVE unless validation gates promote the underlying score.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .composite import rank_gauss, winsorize
from .market_rules import DEFAULT_RULES, MarketRules


@dataclass(frozen=True, slots=True)
class LabelConfig:
    # S_strong weights (spec prior; replace after IC-shrinkage evidence).
    w_resmom: float = 0.30
    w_tq: float = 0.25
    w_h52: float = 0.25
    w_max5: float = -0.20
    khoe_min_score: float = 80.0
    khoe_min_h52: float = 0.85
    khoe_r2_percentile: float = 0.70
    khoe_max1_limit_ratio: float = 0.8
    khoe_adv_floor: float = 10e9
    khoe_max_ret20_rank: float = 0.95
    gem_min_score: float = 70.0
    gem_tq_percentile: float = 0.65
    gem_adv_rank_lo: float = 0.15
    gem_adv_rank_hi: float = 0.60
    gem_av_rank_max: float = 0.40
    gem_av_max: float = 1.5
    gem_top_adv_excluded: int = 100
    gem_rank_change_min: float = 15.0
    gem_weekly_steps: int = 3
    gem_pd_percentile_max: float = 0.80
    week: int = 5


@dataclass(frozen=True, slots=True)
class LabelResult:
    symbol: str
    khoe: bool
    gem: bool
    strength_score: float
    failed_khoe: tuple[str, ...] = field(default_factory=tuple)
    failed_gem: tuple[str, ...] = field(default_factory=tuple)
    unavailable: tuple[str, ...] = field(default_factory=tuple)

    @property
    def label(self) -> str | None:
        if self.gem:
            return "HIDDEN_GEM"
        if self.khoe:
            return "KHOE"
        return None


def strength_score(
    resmom: pd.Series, tq: pd.Series, h52: pd.Series, max5: pd.Series, cfg: LabelConfig | None = None
) -> pd.Series:
    """Percentile (0-100) of 0.30 z(RESMOM)+0.25 z(TQ)+0.25 z(H52)-0.20 z(MAX5) within the given universe."""
    cfg = cfg or LabelConfig()
    def z(s: pd.Series) -> pd.Series:
        return rank_gauss(winsorize(s))

    raw = (
        cfg.w_resmom * z(resmom) + cfg.w_tq * z(tq) + cfg.w_h52 * z(h52) + cfg.w_max5 * z(max5)
    )
    return raw.rank(pct=True) * 100.0


def strength_history(
    panel: Mapping[str, pd.DataFrame], dates: list[pd.Timestamp], universe: list[str], cfg: LabelConfig | None = None
) -> pd.DataFrame:
    """Strength score (date x symbol) at the given dates, ranked within ``universe`` at each date."""
    rows = {}
    for d in dates:
        rows[d] = strength_score(
            *(panel[k].loc[d, universe] for k in ("resid_mom", "trend_q", "high52", "max5")), cfg
        )
    return pd.DataFrame(rows).T


def assign_labels(
    *,
    universe: list[str],
    panel: Mapping[str, pd.DataFrame],
    t: pd.Timestamp,
    adv20: pd.Series,
    av: pd.Series,
    pd_score: pd.Series,
    pd_excluded: set[str],
    ma50: pd.Series,
    ma200: pd.Series,
    close: pd.Series,
    r2_120: pd.Series,
    ret20: pd.Series,
    max1: pd.Series,
    limit: pd.Series,
    cfg: LabelConfig | None = None,
    rules: MarketRules = DEFAULT_RULES,
) -> dict[str, LabelResult]:
    """Labels at date ``t`` for symbols in the tradable ``universe`` (all series indexed by symbol)."""
    del rules
    cfg = cfg or LabelConfig()
    if not universe:
        return {}
    idx = panel["high52"].index
    pos = idx.get_loc(t)
    steps = [pos - cfg.week * k for k in range(cfg.gem_weekly_steps + 1)]
    have_hist = min(steps) >= 0
    dates = [idx[i] for i in steps if i >= 0]
    hist = strength_history(panel, dates, universe, cfg)
    score = hist.loc[t]
    s20_date = idx[pos - 4 * cfg.week] if pos - 4 * cfg.week >= 0 else None
    chg20 = (
        score - strength_history(panel, [s20_date], universe, cfg).iloc[0]
        if s20_date is not None
        else pd.Series(np.nan, index=universe)
    )
    h52 = panel["high52"].loc[t, universe]
    tq = panel["trend_q"].loc[t, universe]
    adv_rank = adv20[universe].rank(pct=True)
    av_rank = av[universe].rank(pct=True)
    top_adv = set(adv20[universe].nlargest(cfg.gem_top_adv_excluded).index)
    r2_thr = r2_120[universe].quantile(cfg.khoe_r2_percentile)
    tq_thr = tq.quantile(cfg.gem_tq_percentile)
    ret20_rank = ret20[universe].rank(pct=True)
    pd_rank = pd_score.reindex(universe).rank(pct=True)
    out: dict[str, LabelResult] = {}
    for s in universe:
        sc = float(score[s])
        khoe_checks = {
            "STRENGTH_SCORE": sc >= cfg.khoe_min_score,
            "TREND_MA": bool(close[s] > ma50[s] > ma200[s]),
            "H52": bool(h52[s] >= cfg.khoe_min_h52),
            "R2_120": bool(r2_120[s] >= r2_thr),
            "NO_LOCK_DRIVEN": bool(max1[s] < cfg.khoe_max1_limit_ratio * limit[s]),
            "ADV_FLOOR": bool(adv20[s] >= cfg.khoe_adv_floor),
            "NOT_PD_EXCLUDED": s not in pd_excluded,
            "NOT_EXHAUSTED": bool(ret20_rank[s] <= cfg.khoe_max_ret20_rank),
        }
        failed_khoe = [k for k, ok in khoe_checks.items() if not ok]
        gem_checks = {
            "GEM_STRENGTH_SCORE": sc >= cfg.gem_min_score,
            "GEM_TREND_QUALITY": bool(tq[s] >= tq_thr),
            "GEM_MID_SMALL_TIER": bool(cfg.gem_adv_rank_lo <= adv_rank[s] <= cfg.gem_adv_rank_hi),
            "GEM_LOW_ATTENTION": bool(
                av_rank[s] <= cfg.gem_av_rank_max and av[s] < cfg.gem_av_max and s not in top_adv
            ),
            "GEM_IMPROVING": bool(
                have_hist
                and chg20[s] >= cfg.gem_rank_change_min
                and all(hist.loc[dates[i], s] > hist.loc[dates[i + 1], s] for i in range(len(dates) - 1))
            ),
            "GEM_PD_BELOW_P80": bool(pd_rank[s] < cfg.gem_pd_percentile_max),
        }
        failed_gem = [k for k, ok in gem_checks.items() if not ok]
        out[s] = LabelResult(
            s,
            not failed_khoe,
            not failed_gem,
            sc,
            tuple(failed_khoe),
            tuple(failed_gem),
            ("QUALITY_SCREEN_NOT_AVAILABLE",),
        )
    return out
