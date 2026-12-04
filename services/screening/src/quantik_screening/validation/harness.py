"""Study harness: runs the methodology-spec §3 workflow on a panel and returns gate evidence.

``run_study(panel, index, config) -> StudyReport`` (JSON-serialisable) whose ``gate_report`` can
be attached to ``ScreeningConfig.gate_report``.

Protocol:
- Weekly signals (every ``rebalance`` sessions), entry at close t+1, hold ``rebalance`` sessions.
- The last ``holdout_sessions`` sessions (24 months by default) are locked: in locked mode they
  are cut from every input *before* anything is computed. Unlocking is done once through a
  ``HoldoutLock``; the pre-holdout results are identical in both modes.
- Composite weights (and, optionally, factor signs) are learned from in-sample (IS) data only,
  or by walk-forward expanding refits; learning frames are truncated at the learning end so
  forward returns never reach beyond it.
- Every trial (factor Q1/Q5, composite variants, IC tests) is registered; DSR uses the
  effective number of trials from correlation clustering and the OOS cross-trial Sharpe variance.
- Robustness: positive calendar years, +1 day lag, doubled costs, trimming ADV extremes, and a
  stationary-bootstrap CI of the mean IC. A failed robustness check caps the tier at EXPERIMENTAL.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from ..composite import CompositeConfig, build_composite, cross_section_z
from ..data import Prepared
from ..factors import FACTOR_NAMES, factor_panel
from ..market_rules import DEFAULT_RULES, MarketRules
from ..serialize import jsonable
from .bootstrap import bootstrap_mean_ci
from .dsr import deflated_sharpe
from .gates import GateConfig, GateInputs, GateReport, Tier, evaluate_gates
from .pbo import pbo_cscv
from .portfolio import BacktestConfig, QuantileResult, perf_stats, quantile_portfolios
from .registry import TrialRegistry
from .stats import forward_returns, ic_series, nw_lags, nw_t

MONTH = 21


class HoldoutLocked(RuntimeError):
    """The holdout was requested while still locked."""


class HoldoutAlreadyUsed(RuntimeError):
    """The holdout may be read exactly once."""


class HoldoutLock:
    """One-shot key for the final holdout."""

    def __init__(self) -> None:
        self._unlocked = False
        self._consumed = False

    @property
    def unlocked(self) -> bool:
        return self._unlocked

    @property
    def consumed(self) -> bool:
        return self._consumed

    def unlock(self) -> None:
        self._unlocked = True

    def consume(self) -> None:
        if not self._unlocked:
            raise HoldoutLocked("holdout is locked")
        if self._consumed:
            raise HoldoutAlreadyUsed("holdout already read once")
        self._consumed = True


@dataclass(frozen=True, slots=True)
class StudyConfig:
    composite: CompositeConfig = field(default_factory=lambda: CompositeConfig(weighting="ic"))
    learn_signs: bool = False  # learn factor signs from IS IC instead of using composite.signs
    walk_forward: bool = False  # expanding refit instead of IS-only weights
    refit_every: int = 252
    rebalance: int = 5  # signal step == holding period (>= T+2)
    holdout_sessions: int = 504  # ~24 months
    is_fraction: float = 0.5  # share of the pre-holdout sessions used as in-sample
    min_history: int = 252
    min_names: int = 30
    adv_floor: float = 1e9
    n_quantiles: int = 5
    top_n: int = 20
    corr_threshold: float = 0.7  # trial clustering
    pbo_blocks: int = 16
    n_boot: int = 1000
    seed: int = 0
    min_year_obs: int = 4
    positive_year_share: float = 0.70
    adv_trim: float = 0.05
    rules: MarketRules = DEFAULT_RULES
    gates: GateConfig = field(default_factory=GateConfig)
    holdout_lock: HoldoutLock | None = None


@dataclass(frozen=True, slots=True)
class StudyReport:
    split: Mapping[str, Any]
    signs: Mapping[str, int]
    weights: tuple[Mapping[str, float], ...]
    n_signal_dates: int
    n_oos_periods: int
    ic: Mapping[str, Any]
    quantiles: Mapping[str, Any]
    top_n: Mapping[str, Any]
    n_trials: int
    effective_n: int
    dsr: float | None
    pbo: float | None
    robustness: Mapping[str, Any]
    holdout: Mapping[str, Any] | None
    warnings: tuple[str, ...]
    gate_inputs: GateInputs
    gate_report: GateReport
    tier: Tier
    trials: tuple[Mapping[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return jsonable(self)  # type: ignore[no-any-return]

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, allow_nan=False)


# ------------------------------------------------------------------ frames
@dataclass(frozen=True, slots=True)
class _Frames:
    price: pd.DataFrame
    ceil: pd.DataFrame
    floor: pd.DataFrame
    adv: pd.DataFrame
    elig: pd.DataFrame
    factors: dict[str, pd.DataFrame]
    index: pd.Series


def _cut(p: Prepared, end: pd.Timestamp) -> Prepared:
    keep = p.bars.index < end
    return Prepared(
        p.symbol, p.exchange, p.bars[keep], p.ret[keep], p.price[keep], p.error_flag[keep],
        p.ceil[keep], p.floor[keep], p.value[keep],
    )


def _frames(prep: Mapping[str, Prepared], index: pd.Series, cfg: StudyConfig) -> _Frames:
    price = pd.DataFrame({s: p.price for s, p in prep.items()}).sort_index()
    ceil = pd.DataFrame({s: p.ceil for s, p in prep.items()}).reindex(price.index).fillna(False).astype(bool)
    floor = pd.DataFrame({s: p.floor for s, p in prep.items()}).reindex(price.index).fillna(False).astype(bool)
    value = pd.DataFrame({s: p.value for s, p in prep.items()}).reindex(price.index)
    adv = value.rolling(20, min_periods=15).mean()
    hist = price.notna().cumsum()
    elig = (adv >= cfg.adv_floor) & price.notna() & (hist >= cfg.min_history)
    fac = factor_panel(prep, index)
    fac = {k: v.reindex(price.index) for k, v in fac.items()}
    return _Frames(price, ceil, floor, adv, elig, fac, index)


# ------------------------------------------------------------------ learning
def _signal_rows(n: int, cfg: StudyConfig) -> list[int]:
    return [i for i in range(cfg.min_history, n) if i % cfg.rebalance == 0]


def _factor_signal(f: _Frames, name: str, rows: list[int]) -> pd.DataFrame:
    sig = f.factors[name].where(f.elig)
    mask = np.zeros(len(sig), dtype=bool)
    mask[rows] = True
    return sig.where(pd.Series(mask, index=sig.index), np.nan, axis=0)


def _raw_ic(f: _Frames, rows: list[int], cfg: StudyConfig, end: int) -> pd.DataFrame:
    """Raw (unsigned) weekly IC per factor using only rows/prices before ``end``."""
    sub = _Frames(*(getattr(f, k).iloc[:end] for k in ("price", "ceil", "floor", "adv", "elig")),
                  {k: v.iloc[:end] for k, v in f.factors.items()}, f.index)
    r = [i for i in rows if i < end]
    fwd = forward_returns(sub.price, cfg.rebalance, 1)
    out = {}
    for name in cfg.composite.signs:
        sig = _factor_signal(sub, name, r)
        out[name] = ic_series(sig, fwd).iloc[r] if r else pd.Series(dtype=float)
    return pd.DataFrame(out)


def _monthly(ic: pd.DataFrame, cfg: StudyConfig) -> pd.DataFrame:
    k = max(1, round(MONTH / cfg.rebalance))
    x = ic.dropna(how="all").reset_index(drop=True)
    if len(x) < k:
        return x.iloc[:0]
    return x.groupby(x.index // k).mean()


@dataclass(frozen=True, slots=True)
class _Segment:
    start: int
    ic_history: pd.DataFrame
    signs: dict[str, int]


def _segments(f: _Frames, rows: list[int], cfg: StudyConfig, is_end: int, n_pre: int) -> list[_Segment]:
    starts = [0]
    if cfg.walk_forward:
        starts += list(range(is_end + cfg.refit_every, n_pre, cfg.refit_every))
    segs = []
    for s in starts:
        learn_end = is_end if s == 0 else s
        raw = _raw_ic(f, rows, cfg, learn_end)
        if cfg.learn_signs:
            signs = {k: (1 if (np.nan_to_num(raw[k].mean()) >= 0) else -1) for k in raw}
        else:
            signs = {k: int(v) for k, v in cfg.composite.signs.items()}
        signed = raw * pd.Series(signs)
        segs.append(_Segment(s, _monthly(signed, cfg), signs))
    return segs


def _composite_signal(
    f: _Frames, rows: list[int], segs: list[_Segment], cfg: StudyConfig, weighting: str
) -> tuple[pd.DataFrame, dict[int, pd.Series]]:
    sig = pd.DataFrame(np.nan, index=f.price.index, columns=f.price.columns)
    used: dict[int, pd.Series] = {}
    for i in rows:
        seg = [s for s in segs if s.start <= i][-1]
        ok = f.elig.iloc[i]
        if int(ok.sum()) < cfg.min_names:
            continue
        raw = pd.DataFrame({k: f.factors[k].iloc[i][ok] for k in seg.signs})
        ccfg = dataclasses.replace(cfg.composite, signs=seg.signs, weighting=weighting)
        hist = seg.ic_history if len(seg.ic_history.columns) else None
        score, w = build_composite(cross_section_z(raw, ccfg), ccfg, ic_history=hist)
        sig.loc[sig.index[i], score.index] = score.to_numpy()
        used[seg.start] = w
    return sig, used


# ------------------------------------------------------------------ evaluation
def _ppy(cfg: StudyConfig) -> float:
    return 252.0 / cfg.rebalance


def _backtest(f: _Frames, sig: pd.DataFrame, cfg: StudyConfig, *, lag: int = 1,
              rules: MarketRules | None = None, top_n: int | None = None) -> QuantileResult:
    bc = BacktestConfig(n_quantiles=cfg.n_quantiles, hold=cfg.rebalance, entry_lag=lag,
                        periods_per_year=_ppy(cfg), top_n=top_n, rules=rules or cfg.rules)
    return quantile_portfolios(sig, f.price, f.ceil, f.floor, f.adv, bc)


def _index_returns(f: _Frames, dates: pd.DatetimeIndex, hold: int) -> pd.Series:
    ix = f.index.reindex(f.price.index).ffill()
    pos = f.price.index.get_indexer(dates)
    v = ix.to_numpy(float)
    out = np.where(pos + hold < len(v), v[np.minimum(pos + hold, len(v) - 1)] / v[pos] - 1.0, np.nan)
    return pd.Series(out, index=dates)


def _ann_excess(a: pd.Series, b: pd.Series, ppy: float) -> float:
    return perf_stats(a, ppy).ann_return - perf_stats(b, ppy).ann_return


def _scaled_rules(r: MarketRules, k: float) -> MarketRules:
    return dataclasses.replace(
        r, fee_per_side=r.fee_per_side * k, sell_tax=r.sell_tax * k,
        slippage_tiers=tuple((a, s * k) for a, s in r.slippage_tiers),
    )


def _trim_adv(sig: pd.DataFrame, adv: pd.DataFrame, frac: float) -> pd.DataFrame:
    rk = adv.where(sig.notna()).rank(axis=1, pct=True)
    return sig.where((rk > frac) & (rk <= 1.0 - frac))


def _ic21(f: _Frames, sig: pd.DataFrame, rows: list[int]) -> pd.Series:
    return ic_series(sig, forward_returns(f.price, MONTH, 1)).iloc[rows].dropna()


def _clean(x: float) -> float | None:
    return None if x is None or not np.isfinite(x) else float(x)


def run_study(panel: Mapping[str, Prepared], index: pd.Series, config: StudyConfig | None = None) -> StudyReport:
    cfg = config or StudyConfig()
    if cfg.rebalance < cfg.rules.settlement_sessions:
        raise ValueError("rebalance period is shorter than the T+2 settlement minimum")
    if not panel:
        raise ValueError("empty panel")
    calendar = pd.DatetimeIndex(sorted(set().union(*(p.bars.index for p in panel.values()))))
    n = len(calendar)
    h0 = n - cfg.holdout_sessions
    if h0 <= cfg.min_history + 3 * MONTH:
        raise ValueError("panel too short for the requested holdout")
    h0_date = calendar[h0]
    pre_panel = {s: _cut(p, h0_date) for s, p in panel.items()}
    pre_index = index[index.index < h0_date]
    f = _frames(pre_panel, pre_index, cfg)  # locked holdout never enters any computation
    n_pre = len(f.price)
    is_end = int(n_pre * cfg.is_fraction)
    rows = _signal_rows(n_pre, cfg)
    segs = _segments(f, rows, cfg, is_end, n_pre)
    signs = segs[0].signs

    main, used = _composite_signal(f, rows, segs, cfg, cfg.composite.weighting)
    res = _backtest(f, main, cfg, top_n=cfg.top_n)
    master = res.net.index
    ppy = _ppy(cfg)
    is_cut = f.price.index[is_end]
    oos_m = master >= is_cut
    is_m = ~oos_m

    # ---- trials
    reg = TrialRegistry()
    reindex = lambda s: s.reindex(master).fillna(0.0)
    reg.register("composite:main:Q5", res.net[cfg.n_quantiles])
    reg.register("composite:main:topN", reindex(res.topn_net))  # type: ignore[arg-type]
    alt = "ew" if cfg.composite.weighting != "ew" else "ic"
    alt_sig, _ = _composite_signal(f, rows, segs, cfg, alt)
    alt_res = _backtest(f, alt_sig, cfg)
    reg.register(f"composite:{alt}:Q5", reindex(alt_res.net[cfg.n_quantiles]))
    for name in FACTOR_NAMES:
        fr = _backtest(f, _factor_signal(f, name, rows), cfg)
        reg.register(f"{name}:Q1", reindex(fr.net[1]))
        reg.register(f"{name}:Q{cfg.n_quantiles}", reindex(fr.net[cfg.n_quantiles]))
        for h in (cfg.rebalance, MONTH):
            reg.note(f"ic:{name}:h{h}")
    n_eff = reg.effective_n(cfg.corr_threshold)

    # ---- IC / gate evidence (OOS only)
    oos_rows = [i for i in rows if i >= is_end]
    ic21 = _ic21(f, main, oos_rows)
    lag = max(nw_lags(len(ic21)), MONTH // cfg.rebalance)
    k = max(1, round(MONTH / cfg.rebalance))
    ic_m = ic21.iloc[::k]
    icir_m = float(ic_m.mean() / ic_m.std(ddof=1)) if len(ic_m) > 2 and ic_m.std(ddof=1) > 1e-12 else float("nan")
    top = res.net[cfg.n_quantiles]
    uni = res.universe_net
    bench = _index_returns(f, master, cfg.rebalance)
    top_oos, uni_oos, bench_oos = top[oos_m], uni[oos_m], bench[oos_m]
    perf_oos, perf_is = perf_stats(top_oos, ppy), perf_stats(top[is_m], ppy)
    idx_perf = perf_stats(bench_oos, ppy)
    rho = float("nan")
    gm = res.gross[oos_m].mean().to_numpy()
    if np.ptp(gm) > 0:
        rho = float(stats.spearmanr(np.arange(1, cfg.n_quantiles + 1), gm).statistic)
    turnover_m = float(res.turnover[cfg.n_quantiles][oos_m].mean() * MONTH / cfg.rebalance)

    dsr = pbo = None
    if len(top_oos) > 3 and reg.n_trials > 1:
        v = reg.sharpe_variance(master[oos_m])
        dsr = _clean(deflated_sharpe(top_oos.to_numpy(), v, n_eff))
    mat = reg.matrix().dropna()
    if mat.shape[1] >= 2 and len(mat) >= 2 * cfg.pbo_blocks:
        pbo = float(pbo_cscv(mat.to_numpy(), s=cfg.pbo_blocks, max_combinations=3000, seed=cfg.seed).pbo)

    gi = GateInputs(
        is_composite=True,
        nw_t=_clean(nw_t(ic21, lags=lag, min_obs=8)),
        mean_ic_21=_clean(float(ic21.mean())) if len(ic21) else None,
        icir_monthly=_clean(icir_m),
        top_quintile_excess_ew=_clean(_ann_excess(top_oos, uni_oos, ppy)),
        top_quintile_excess_index=_clean(perf_oos.ann_return - idx_perf.ann_return),
        oos_sharpe=_clean(perf_oos.sharpe),
        is_sharpe=_clean(perf_is.sharpe),
        dsr=dsr, pbo=pbo, quantile_rho=_clean(rho), turnover_monthly=_clean(turnover_m),
        max_dd=_clean(perf_oos.max_dd), index_max_dd=_clean(idx_perf.max_dd),
    )

    # ---- robustness
    def excess_of(r: QuantileResult) -> float:
        m = r.net.index >= is_cut
        return _ann_excess(r.net[cfg.n_quantiles][m], r.universe_net[m], ppy)

    years = ic21.groupby(ic21.index.year).agg(["mean", "count"])
    years = years[years["count"] >= cfg.min_year_obs]
    pos_share = float((years["mean"] > 0).mean()) if len(years) else float("nan")
    lagged = _backtest(f, main, cfg, lag=2)
    cost2 = _backtest(f, main, cfg, rules=_scaled_rules(cfg.rules, 2.0))
    trimmed = _backtest(f, _trim_adv(main, f.adv, cfg.adv_trim), cfg)
    lo = hi = float("nan")
    if len(ic21) >= 2:
        lo, hi, _ = bootstrap_mean_ci(ic21.to_numpy(), cfg.n_boot, seed=cfg.seed)
    rob = {
        "positive_year_share": _clean(pos_share),
        "positive_years_ok": bool(np.isfinite(pos_share) and pos_share >= cfg.positive_year_share),
        "lag_plus_1_excess": _clean(excess_of(lagged)),
        "lag_plus_1_ok": bool(excess_of(lagged) > 0),
        "double_cost_excess": _clean(excess_of(cost2)),
        "double_cost_ok": bool(excess_of(cost2) > 0),
        "adv_trim_excess": _clean(excess_of(trimmed)),
        "adv_trim_ok": bool(excess_of(trimmed) > 0),
        "ic_bootstrap_ci": [_clean(lo), _clean(hi)],
        "ic_bootstrap_ok": bool(np.isfinite(lo) and lo > 0),
    }
    rob["all_ok"] = all(v for k2, v in rob.items() if k2.endswith("_ok"))

    report = evaluate_gates(gi, cfg.gates)
    if report.tier is Tier.VERIFIED and not rob["all_ok"]:
        report = GateReport({**report.results, "robustness": False}, Tier.EXPERIMENTAL,
                            (*report.failed, "robustness"), report.unavailable)
    else:
        report = dataclasses.replace(report, results={**report.results, "robustness": bool(rob["all_ok"])})

    holdout = None
    lock = cfg.holdout_lock
    if lock is not None and lock.unlocked:
        lock.consume()
        holdout = _holdout(panel, index, cfg, segs, h0_date, ppy)

    warns = []
    if len(f.price.index) / 252 < 8:
        warns.append("LESS_THAN_8_YEARS")
    if int(oos_m.sum()) * cfg.rebalance / MONTH < 60:
        warns.append("LESS_THAN_60_MONTHLY_OOS_OBSERVATIONS")
    if int(f.elig.iloc[-1].sum()) < 100:
        warns.append("FEWER_THAN_100_NAMES_PER_DATE")

    q_ann = {str(q): _clean(perf_stats(res.net[q][oos_m], ppy).ann_return) for q in res.net.columns}
    tn = res.topn_net
    return StudyReport(
        split={"n_sessions": n, "is_end": is_cut.date().isoformat(), "holdout_start": h0_date.date().isoformat(),
               "holdout_sessions": cfg.holdout_sessions, "holdout_status": "READ" if holdout else "LOCKED"},
        signs=signs,
        weights=tuple({str(k2): float(v) for k2, v in w.items()} for _, w in sorted(used.items())),
        n_signal_dates=len(rows), n_oos_periods=int(oos_m.sum()),
        ic={"oos_mean_ic_21": gi.mean_ic_21, "nw_t": gi.nw_t, "nw_lags": lag, "icir_monthly": gi.icir_monthly,
            "n_obs": len(ic21)},
        quantiles={"oos_net_ann_by_quantile": q_ann, "rho": gi.quantile_rho,
                   "universe_net_ann": _clean(perf_stats(uni_oos, ppy).ann_return),
                   "index_ann": _clean(idx_perf.ann_return)},
        top_n={"n": cfg.top_n, "oos_net_ann": _clean(perf_stats(tn[oos_m], ppy).ann_return) if tn is not None else None,
               "oos_sharpe": _clean(perf_stats(tn[oos_m], ppy).sharpe) if tn is not None else None},
        n_trials=reg.n_trials, effective_n=n_eff, dsr=dsr, pbo=pbo, robustness=rob, holdout=holdout,
        warnings=tuple(warns), gate_inputs=gi, gate_report=report, tier=report.tier,
        trials=tuple(reg.to_records()),
    )


def _holdout(panel: Mapping[str, Prepared], index: pd.Series, cfg: StudyConfig, segs: list[_Segment],
             h0_date: pd.Timestamp, ppy: float) -> dict[str, Any]:
    """Confirmatory read of the holdout with weights learned before it (never refit on it)."""
    f = _frames(panel, index, cfg)
    h0 = int(f.price.index.get_indexer([h0_date])[0])
    rows = _signal_rows(len(f.price), cfg)
    seg = segs[-1]
    sig, _ = _composite_signal(f, [i for i in rows if i >= h0], [dataclasses.replace(seg, start=0)], cfg,
                               cfg.composite.weighting)
    res = _backtest(f, sig, cfg)
    ic = _ic21(f, sig, [i for i in rows if i >= h0])
    top, uni = res.net[cfg.n_quantiles], res.universe_net
    pf = perf_stats(top, ppy)
    return {"n_periods": len(top), "mean_ic_21": _clean(float(ic.mean())) if len(ic) else None,
            "top_net_ann": _clean(pf.ann_return), "sharpe": _clean(pf.sharpe),
            "excess_vs_ew": _clean(_ann_excess(top, uni, ppy))}
