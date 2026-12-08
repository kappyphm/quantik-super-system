"""Shared research lab for the deep analysis engine (services/analysis/app/deep.py).

Every researcher uses the same universe, evaluation dates, forward returns and metrics.

Protocol (enforced in code):
- Design / selection uses split="IS" only: evaluation dates 2019-03-01 .. 2022-12-31.
- split="OOS" (2023-01-01 .. 2026-11) is the locked holdout. It only opens with the coordinator's
  key in LAB_HOLDOUT_UNLOCK. Researchers never open it; the coordinator evaluates each proposal
  on the holdout once.

Data: daily bars of 711 HOSE/HNX symbols + VNINDEX (DNSE chart API) in LAB_DATA_DIR
(prices are thousand VND, back-adjusted). Price data is never written into the repo.

Main entry points
- load()                       -> Universe (bars per symbol, VNINDEX, exchange map)
- eval_dates(split)            -> list of evaluation dates (every 10 sessions)
- panel(fn, split)             -> DataFrame: one row per (t, sym) with fn's features + outcomes
- ic_table(df, cols)           -> rank IC (Newey-West t) overall and by year
- quintiles(df, col)           -> mean excess 10-session return per quintile (bps)
- engine_panel(module_dir, split) -> run a deep.py variant like the production pipeline
- engine_metrics(df)           -> score IC, action buckets, band coverage, calibration, plans
Outcomes in every panel row
- fwd_oc : return from open of t+1 to close of t+10 (the tradable outcome)
- fwd_cc : close t -> close t+10 (for band / probability calibration)
- ex     : fwd_oc minus the equal-weight mean of all eligible symbols at t
- fwd_hi_path / fwd_lo_path are NOT exposed; use future_bars(sym, t, n) inside an outcome
  function only (see panel(..., outcome_fn=...)) for trade-plan studies.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
from dataclasses import dataclass
from datetime import date
from multiprocessing import Pool
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

DATA = Path(os.environ.get("LAB_DATA_DIR", "/tmp/claude-0/s/056851791734/scratchpad/valdata"))
REPO = Path(__file__).resolve().parents[2]
H = 10
STEP = 10
MIN_ADV_VND = 5e9
LOOKBACK = 252
START = pd.Timestamp("2019-03-01")
SPLIT = pd.Timestamp("2023-01-01")
_KEY_SHA256 = "16d52b3925bb1c39aeaa28f5848115e4dc1992bdf7546a9a4c2273f3d3750518"  # coordinator holds the key outside the repo


def _holdout_open() -> bool:
    import hashlib
    key = os.environ.get("LAB_HOLDOUT_UNLOCK", "")
    return bool(key) and hashlib.sha256(key.encode()).hexdigest() == _KEY_SHA256


@dataclass
class Universe:
    bars: dict          # sym -> DataFrame(o,h,l,c,v) indexed by session date
    index: pd.DataFrame  # VNINDEX daily (o,h,l,c,v)
    exchange: dict      # sym -> "HOSE" | "HNX"


_U: Universe | None = None


def _read(path):
    d = pd.read_csv(path)
    d["d"] = (pd.to_datetime(d.t, unit="s") + pd.Timedelta(hours=7)).dt.normalize()
    d = d.drop_duplicates("d").set_index("d").sort_index()[["o", "h", "l", "c", "v"]]
    return d[(d.c > 0) & (d.o > 0) & (d.h > 0) & (d.l > 0)].astype(float)


def load() -> Universe:
    global _U
    if _U is None:
        ex = json.load(open(REPO / "research" / "analysis-engine-validation" / "symbols.json"))
        bars = {}
        for f in os.listdir(DATA / "eq"):
            if f.endswith(".csv"):
                d = _read(DATA / "eq" / f)
                if len(d) >= 300:
                    bars[f[:-4]] = d
        _U = Universe(bars=bars, index=_read(DATA / "VNINDEX.csv"), exchange=ex)
    return _U


def eval_dates(split: str = "IS") -> list[pd.Timestamp]:
    u = load()
    dates = [d for d in u.index.index if d >= START]
    dates = dates[:-H - 1][::STEP]
    if split == "IS":
        return [d for d in dates if d < SPLIT]
    if split in ("OOS", "ALL"):
        if not _holdout_open():
            raise PermissionError("holdout 2023-2026 is locked: design on split='IS' only")
        return [d for d in dates if d >= SPLIT] if split == "OOS" else dates
    raise ValueError(split)


def history(sym: str, t: pd.Timestamp, n: int = LOOKBACK) -> pd.DataFrame | None:
    """Last n sessions of sym up to and including t (None if not traded at t or too short)."""
    df = load().bars.get(sym)
    if df is None:
        return None
    pos = df.index.searchsorted(t, side="right")
    if pos < n or df.index[pos - 1] != t:
        return None
    return df.iloc[pos - n:pos]


def index_history(t: pd.Timestamp, n: int = LOOKBACK) -> pd.DataFrame:
    ix = load().index
    return ix[ix.index <= t].iloc[-n:]


def future_bars(sym: str, t: pd.Timestamp, n: int = H) -> pd.DataFrame | None:
    """The n sessions after t. Only for outcome functions, never for features."""
    df = load().bars[sym]
    pos = df.index.searchsorted(t, side="right")
    if pos + n > len(df):
        return None
    return df.iloc[pos:pos + n]


def eligible(t: pd.Timestamp):
    """Symbols traded at t with >=252 sessions, 10 future sessions and ADV20 >= 5bn VND."""
    out = []
    for s, df in load().bars.items():
        pos = df.index.searchsorted(t, side="right")
        if pos < LOOKBACK or df.index[pos - 1] != t or pos + H > len(df):
            continue
        last = df.iloc[pos - 20:pos]
        if float((last.c * 1000 * last.v).mean()) >= MIN_ADV_VND:
            out.append(s)
    return out


def _panel_date(args):
    t, fn, outcome_fn = args
    ih = index_history(t)
    rows = []
    for s in eligible(t):
        hist = history(s, t)
        fut = future_bars(s, t)
        try:
            feats = fn(hist, ih, s) if fn is not None else {}
        except Exception as exc:  # a feature crash is data, not a reason to stop
            feats = {"_error": repr(exc)[:120]}
        if feats is None:
            continue
        c0, o1, cH = float(hist.c.iloc[-1]), float(fut.o.iloc[0]), float(fut.c.iloc[-1])
        row = {"t": t, "sym": s, "exchange": load().exchange.get(s, "HOSE"),
               "fwd_oc": cH / o1 - 1, "fwd_cc": cH / c0 - 1, **feats}
        if outcome_fn is not None:
            row.update(outcome_fn(hist, fut, feats, s) or {})
        rows.append(row)
    return rows


def panel(fn: Callable | None, split: str = "IS", outcome_fn: Callable | None = None, workers: int = 2) -> pd.DataFrame:
    """fn(hist_252_bars, vnindex_252_bars, sym) -> dict of features using data <= t only.
    outcome_fn(hist, future_10_bars, feats, sym) -> dict of realised outcomes (optional)."""
    dates = eval_dates(split)
    load()
    args = [(t, fn, outcome_fn) for t in dates]
    if workers > 1:
        with Pool(workers) as p:
            parts = p.map(_panel_date, args)
    else:
        parts = [_panel_date(a) for a in args]
    df = pd.DataFrame([r for part in parts for r in part])
    if len(df):
        df["ex"] = df.fwd_oc - df.groupby("t").fwd_oc.transform("mean")
    return df


def nw_t(x, lag: int = 2) -> float:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10 or x.std() == 0:
        return float("nan")
    e = x - x.mean()
    v = e @ e / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / math.sqrt(v / n))


def ic_series(df: pd.DataFrame, col: str, target: str = "fwd_oc") -> pd.Series:
    def one(g):
        if g[col].notna().sum() < 20 or g[col].nunique() < 3:
            return np.nan
        return g[col].rank().corr(g[target].rank())
    return df.groupby("t").apply(one, include_groups=False).dropna()


def ic_table(df: pd.DataFrame, cols, target: str = "fwd_oc") -> pd.DataFrame:
    rows = {}
    for c in cols:
        s = ic_series(df, c, target)
        r = {"IC": s.mean(), "t": nw_t(s.values), "hit": (s > 0).mean(), "n": len(s)}
        for y, g in s.groupby(s.index.year):
            r[str(y)] = g.mean()
        rows[c] = r
    return pd.DataFrame(rows).T


def quintiles(df: pd.DataFrame, col: str) -> dict:
    q = df.groupby("t")[col].transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) + 1 if x.notna().sum() >= 10 else np.nan)
    return (df.groupby(q).ex.mean() * 1e4).round(1).to_dict()


# ----------------------------------------------------------------------------- engine variants
def _load_engine(module_dir: str):
    """Import app.deep / app.scoring from a services/analysis-like directory (fresh module objects)."""
    base = Path(module_dir)
    mods = {}
    for name in ("scoring", "deep"):
        spec = importlib.util.spec_from_file_location(f"lab_{abs(hash(str(base)))}_{name}", base / "app" / f"{name}.py")
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        mods[name] = m
    deep = mods["deep"]
    orig = deep.data_quality
    deep.data_quality = lambda bars, today=None: orig(bars, today=date.fromisoformat(str(bars[-1]["date"])[:10]))
    return mods["scoring"], deep


def _bars(df):
    return [{"date": i.strftime("%Y-%m-%d"), "open": r.o, "high": r.h, "low": r.l, "close": r.c, "volume": r.v}
            for i, r in zip(df.index, df.itertuples())]


_ENGINE = {}


def _engine_date(args):
    t, module_dir, pass_exchange = args
    if module_dir not in _ENGINE:
        _ENGINE[module_dir] = _load_engine(module_dir)
    scoring, deep = _ENGINE[module_dir]
    ib = _bars(index_history(t))
    rows = []
    for s in eligible(t):
        hist, fut = history(s, t), future_bars(s, t)
        bars = _bars(hist)
        sc = scoring.score_symbol(s, bars, ib)
        kw = {"exchange": load().exchange.get(s)} if pass_exchange else {}
        try:
            dp = deep.build_deep_report(s, bars, ib, sc, **kw)
        except Exception as exc:
            rows.append({"t": t, "sym": s, "crash": repr(exc)[:200]})
            continue
        sim, plan, ag = dp["simulation_risk"], dp["trade_plan"], dp["agreement"]
        c0, o1, cH = float(hist.c.iloc[-1]), float(fut.o.iloc[0]), float(fut.c.iloc[-1])
        plan_r = None
        scale = dp.get("price_scale_applied", 1.0)
        sl, tp, en = plan.get("stop_loss"), plan.get("take_profit"), plan.get("entry")
        if sl and tp and en and en > sl:
            plan_r = (cH * scale - en) / (en - sl)
            for hh, ll in zip(fut.h.values * scale, fut.l.values * scale):
                if ll <= sl:
                    plan_r = -1.0
                    break
                if hh >= tp:
                    plan_r = (tp - en) / (en - sl)
                    break
        rows.append({
            "t": t, "sym": s, "score": dp["final_score"]["score"], "rank": dp["final_score"]["rank"],
            **{f"f_{k}": v for k, v in dp["final_score"]["factors"].items()},
            "action": dp["action"]["action"], "timing": ag.get("timing"), "regime": dp["index_regime"]["regime"],
            "plan_valid": bool(plan.get("valid")), "plan_r": plan_r,
            "prob_up": sim.get("prob_up"), "p05": sim.get("return_p05"), "p95": sim.get("return_p95"),
            "lock": sim.get("lock_risk_prob_loss_gt_3pct"),
            "fwd_oc": cH / o1 - 1, "fwd_cc": cH / c0 - 1,
            "report": dp if os.environ.get("LAB_KEEP_REPORT") else None,
        })
    return rows


def engine_panel(module_dir: str | None = None, split: str = "IS", pass_exchange: bool = False, workers: int = 2) -> pd.DataFrame:
    """Run a deep.py variant (directory containing app/deep.py and app/scoring.py) on split dates."""
    module_dir = str(module_dir or (REPO / "services" / "analysis"))
    dates = eval_dates(split)
    load()
    args = [(t, module_dir, pass_exchange) for t in dates]
    if workers > 1:
        with Pool(workers) as p:
            parts = p.map(_engine_date, args)
    else:
        parts = [_engine_date(a) for a in args]
    df = pd.DataFrame([r for part in parts for r in part])
    if "crash" in df:
        df = df[df.crash.isna()].drop(columns="crash")
    df = df.drop(columns=["report"], errors="ignore")
    df["ex"] = df.fwd_oc - df.groupby("t").fwd_oc.transform("mean")
    return df


def engine_metrics(df: pd.DataFrame) -> dict:
    s = ic_series(df, "score")
    y = (df.fwd_cc > 0).astype(float)
    base = y.mean()
    out = {
        "rows": int(len(df)), "dates": int(df.t.nunique()),
        "score_ic": float(s.mean()), "score_ic_t": nw_t(s.values),
        "score_quintiles_bps": quintiles(df, "score"),
        "actions": {a: {"share": float((df.action == a).mean()), "ex_bps": float(g.ex.mean() * 1e4), "n": int(len(g))}
                    for a, g in df.groupby("action")},
        "band_coverage": float(((df.fwd_cc >= df.p05) & (df.fwd_cc <= df.p95)).mean()),
        "below_p05": float((df.fwd_cc < df.p05).mean()), "above_p95": float((df.fwd_cc > df.p95).mean()),
        "lock_pred": float(df.lock.mean()), "lock_real": float((df.fwd_cc < -0.03).mean()),
        "prob_up_bss": float(1 - ((df.prob_up - y) ** 2).mean() / ((base - y) ** 2).mean()),
        "plan_valid_share": float(df.plan_valid.mean()),
        "plan_valid_mean_r": float(df.loc[df.plan_valid, "plan_r"].mean()),
    }
    return out
