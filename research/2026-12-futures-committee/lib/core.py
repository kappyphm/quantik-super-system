"""Shared research harness for VN30F (quant-firm protocol).

Data: data/{f1,f2,idx}_{1D,5,1}.csv (DNSE chart API, UTC epoch seconds).
Every strategy variant evaluated MUST be registered with `register()` so the
trial count N used for the Deflated Sharpe Ratio and PBO is honest.
"""
from __future__ import annotations
import json, os, fcntl
import numpy as np, pandas as pd
from scipy import stats as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data"); OUT = os.path.join(ROOT, "out")
TICK = 0.1; COMM = (3000 + 2700) / 1e5; HOLD = 2550 / 1e5; MULT = 1e5; MARGIN = 0.20
AM = [f"{h:02d}:{m:02d}" for h in (9, 10, 11) for m in range(0, 60, 5) if (h, m) <= (11, 25)]
PM = [f"{h:02d}:{m:02d}" for h in (13, 14) for m in range(0, 60, 5) if (h, m) <= (14, 25)]
LAB = AM + PM  # 54 continuous 5-min bars, labelled by bar open time (ICT)

def rt_cost(slip_ticks: float = 1.0) -> float:
    """Round-trip cost per contract in index points."""
    return 2 * (COMM + slip_ticks * TICK)

def load(tag: str, res: str) -> pd.DataFrame:
    d = pd.read_csv(f"{D}/{tag}_{res}.csv")
    d["dt"] = pd.to_datetime(d.t, unit="s") + pd.Timedelta(hours=7)
    d["date"] = d.dt.dt.normalize(); d["lab"] = d.dt.dt.strftime("%H:%M")
    return d

def third_thu(y, mo):
    d = pd.date_range(f"{y}-{mo:02d}-01", periods=31, freq="D"); d = d[d.month == mo]
    return d[d.dayofweek == 3][2]

_PANEL = {}
def panel(tag: str = "f1"):
    """Session x label pivots O,H,L,C,V of 5-min continuous bars (NaN where missing),
    plus a daily frame with open/close(ATC or 14:25)/prev close/roll flag."""
    if tag in _PANEL: return _PANEL[tag]
    f = load(tag, "5"); days = pd.DatetimeIndex(sorted(f.date.unique()))
    g = f[f.lab.isin(LAB)]
    piv = {k: g.pivot_table(index="date", columns="lab", values=k, aggfunc="last").reindex(index=days, columns=LAB)
           for k in "ohlcv"}
    atc = f[f.lab == "14:45"].set_index("date").c.reindex(days)
    day = pd.DataFrame(index=days)
    day["open"] = piv["o"]["09:00"]; day["c1425"] = piv["c"]["14:25"]
    day["close"] = atc.fillna(day.c1425)
    roll = pd.Series(False, index=days)
    for y in range(2018, 2028):
        for mo in range(1, 13):
            e = third_thu(y, mo)
            if e < days[0] or e >= days[-1]: continue
            E = days[days <= e][-1]; nxt = days[days > E]
            if len(nxt): roll[nxt[0]] = True
    day["roll"] = roll
    day["nbars"] = piv["c"].notna().sum(axis=1)
    _PANEL[tag] = (piv, day)
    return piv, day

# ---------------------------------------------------------------- metrics
def daily_series(trades: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """Per-session net P&L in points (one contract), zeros on no-trade days."""
    s = trades.groupby("date").pnl_pts.sum() if len(trades) else pd.Series(dtype=float)
    return s.reindex(days, fill_value=0.0)

def sharpe(x) -> float:
    x = np.asarray(x, float); sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(252)) if sd > 0 else np.nan

def nw_t(x, lag: int = 5) -> float:
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    v = e @ e / n
    for k in range(1, lag + 1): v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / np.sqrt(v / n)) if v > 0 else np.nan

def block_boot_sr(x, reps=2000, block=10, seed=0):
    rng = np.random.default_rng(seed); x = np.asarray(x, float); n = len(x); out = []
    for _ in range(reps):
        idx = []; 
        while len(idx) < n:
            s = rng.integers(n); L = rng.geometric(1 / block); idx.extend((s + np.arange(L)) % n)
        out.append(sharpe(x[idx[:n]]))
    return np.nanpercentile(out, [2.5, 97.5])

def psr(x, sr0_ann=0.0):
    """Probabilistic Sharpe Ratio (Bailey & Lopez de Prado 2012) on daily data."""
    x = np.asarray(x, float); n = len(x); sr = x.mean() / x.std(ddof=1); sr0 = sr0_ann / np.sqrt(252)
    g3 = st.skew(x); g4 = st.kurtosis(x, fisher=False)
    return float(st.norm.cdf((sr - sr0) * np.sqrt(n - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)))

def dsr(x, n_trials: int, sr_var_ann: float):
    """Deflated Sharpe Ratio: PSR against the expected max SR of N trials."""
    em = 0.5772156649
    v = sr_var_ann
    sr0 = np.sqrt(v) * ((1 - em) * st.norm.ppf(1 - 1 / n_trials) + em * st.norm.ppf(1 - 1 / (n_trials * np.e)))
    return psr(x, sr0), float(sr0)

def maxdd(x):
    c = np.cumsum(x); return float((c - np.maximum.accumulate(np.maximum(c, 0))).min())

def report(name: str, daily: pd.Series, trades: pd.DataFrame | None = None) -> dict:
    x = daily.values
    r = dict(name=name, n_days=len(x), n_trades=int(len(trades)) if trades is not None else None,
             exp_pts=float(trades.pnl_pts.mean()) if trades is not None and len(trades) else None,
             win=float((trades.pnl_pts > 0).mean()) if trades is not None and len(trades) else None,
             sharpe=sharpe(x), nw_t=nw_t(x), ann_pts=float(x.mean() * 252), maxdd_pts=maxdd(x),
             yrs_pos=int((daily.groupby(daily.index.year).sum() > 0).sum()), yrs=int(daily.index.year.nunique()))
    yr = daily.groupby(daily.index.year).apply(lambda s: sharpe(s.values))
    r["sr_by_year"] = {int(k): round(float(v), 2) for k, v in yr.items()}
    r["sr_2023plus"] = sharpe(daily[daily.index >= "2023-01-01"].values)
    return r

# ---------------------------------------------------------------- trial registry
def register(family: str, name: str, daily: pd.Series, params: dict | None = None, agent: str = ""):
    """Append the daily P&L of a variant to the shared registry (counts toward N)."""
    os.makedirs(f"{OUT}/trials", exist_ok=True)
    key = f"{family}__{name}".replace("/", "_").replace(" ", "_")
    daily.rename("pnl").to_csv(f"{OUT}/trials/{key}.csv")
    line = json.dumps(dict(family=family, name=name, agent=agent, params=params or {},
                           sharpe=sharpe(daily.values), nw_t=nw_t(daily.values)))
    with open(f"{OUT}/trials.jsonl", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); fh.write(line + "\n"); fcntl.flock(fh, fcntl.LOCK_UN)
    return key

def trials_matrix() -> pd.DataFrame:
    import glob
    cols = {os.path.basename(p)[:-4]: pd.read_csv(p, index_col=0, parse_dates=True).pnl
            for p in glob.glob(f"{OUT}/trials/*.csv")}
    return pd.DataFrame(cols).fillna(0.0)

def pbo_cscv(M: pd.DataFrame, S: int = 16) -> float:
    """Probability of Backtest Overfitting via CSCV (Bailey, Borwein, Lopez de Prado, Zhu 2017)."""
    from itertools import combinations
    X = M.values; T = len(X) - len(X) % S; blocks = np.array_split(np.arange(T), S); lam = []
    for comb in combinations(range(S), S // 2):
        tr = np.concatenate([blocks[i] for i in comb]); te = np.concatenate([blocks[i] for i in range(S) if i not in comb])
        srt = X[tr].mean(0) / (X[tr].std(0) + 1e-12); sre = X[te].mean(0) / (X[te].std(0) + 1e-12)
        best = np.argmax(srt); rank = (sre < sre[best]).sum() + 0.5 * ((sre == sre[best]).sum() - 1)
        w = (rank + 1) / (X.shape[1] + 1); lam.append(np.log(w / (1 - w)))
    return float((np.array(lam) <= 0).mean())

def walk_forward(variants: dict[str, pd.Series], start="2020-11-01", min_train_m=24, step_m=6) -> pd.Series:
    """Expanding-window selection: each test block uses the variant with the best train Sharpe
    (flat if best <= 0). Returns the OOS daily series."""
    M = pd.DataFrame(variants).fillna(0.0); idx = M.index; out = []
    t0 = pd.Timestamp(start)
    while t0 < idx[-1]:
        t1 = t0 + pd.DateOffset(months=step_m); tr = M[M.index < t0]; te = M[(M.index >= t0) & (M.index < t1)]
        if len(tr) > 21 * min_train_m and len(te):
            srs = tr.apply(lambda s: sharpe(s.values)); b = srs.idxmax()
            out.append(te[b] if srs[b] > 0 else te[b] * 0)
        t0 = t1
    return pd.concat(out) if out else pd.Series(dtype=float)
