"""Desk A engine: numpy session x label simulations + DEV-only reporting."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import numpy as np, pandas as pd
from core import *
from core import LAB, rt_cost, register, sharpe, nw_t, maxdd, panel
import baseline

DEV_END = pd.Timestamp("2024-07-01")
AGENT = "desk-intraday"
NL = len(LAB); IX = {l: i for i, l in enumerate(LAB)}
LAST_ENTRY = IX["14:15"]

def arrays(piv):
    C = piv["c"].ffill(axis=1)
    O = piv["o"].fillna(C.shift(1, axis=1)).fillna(C)
    H = piv["h"].ffill(axis=1); L = piv["l"].ffill(axis=1)
    V = piv["v"].fillna(0.0)
    return O.values, H.values, L.values, C.values, V.values

def pos_pnl(P, O, C, slip=1.0):
    """P[:,k] = position held from fill at O[:,k] to next fill (O[:,k+1], or C[:,-1] for k=NL-1).
    Decision for P[:,k] must use info up to close of bar k-1. Returns daily pnl (pts) and n entries."""
    P = np.nan_to_num(P)
    px = np.concatenate([O, C[:, -1:]], axis=1)
    gross = np.nansum(P * np.diff(px, axis=1), axis=1)
    Pz = np.concatenate([np.zeros((len(P), 1)), P, np.zeros((len(P), 1))], axis=1)
    turns = np.abs(np.diff(Pz, axis=1)).sum(axis=1)
    entries = ((Pz[:, 1:] != 0) & (Pz[:, 1:] != Pz[:, :-1])).sum(axis=1)
    return gross - turns * rt_cost(slip) / 2, entries

def orb_gen(piv, day, keep=None, conf_l=None, conf_s=None, mode="concurrent", slip=1.0, nb=3, s0=0):
    """Baseline ORB with optional day filter `keep` and per-bar confirmation masks.
    mode 'concurrent': wait for a bar where breakout and confirmation coincide.
    mode 'first': first futures breakout must be confirmed, else skip the day."""
    O, H, L, C, _ = arrays(piv); rows = []
    hraw = piv["h"].values
    for i, d in enumerate(day.index):
        if day.nbars.iloc[i] < 40 or (keep is not None and not keep[i]): continue
        if np.isnan(hraw[i, s0:s0 + nb]).any(): continue
        hi, lo = np.nanmax(H[i, s0:s0 + nb]), np.nanmin(L[i, s0:s0 + nb]); pos = 0; en = None
        for k in range(s0 + nb, NL - 1):
            c = C[i, k]
            if pos == 0:
                if k > LAST_ENTRY: break
                b = 1 if c > hi else -1 if c < lo else 0
                if b and conf_l is not None:
                    ok = conf_l[i, k] if b == 1 else conf_s[i, k]
                    if not ok:
                        if mode == "first": break
                        continue
                if b: pos = b; en = O[i, k + 1]; ie = k + 1
            elif (pos == 1 and c < lo) or (pos == -1 and c > hi):
                rows.append((d, pos, en, O[i, k + 1], ie, k + 1)); pos = 9; break
        if pos in (1, -1): rows.append((d, pos, en, C[i, -1], ie, NL))
    t = pd.DataFrame(rows, columns=["date", "dir", "entry", "exit", "ie", "ix"])
    t["pnl_pts"] = t.dir * (t.exit - t.entry) - rt_cost(slip)
    return t

def trades_to_daily(t, days):
    return daily_series(t, days)

_B = {}
def orb15_daily():
    if "b" not in _B:
        _B["b"] = pd.read_csv(os.path.join(OUT, "trials", "baseline__ORB15.csv"), index_col=0, parse_dates=True).pnl
    return _B["b"]

def dev_stats(name, ds, ds2, n_tr):
    """DEV-only statistics. ds, ds2: full-sample daily pnl at 1/2 ticks; n_tr: per-day trade counts (Series)."""
    m = ds.index < DEV_END; x = ds[m]; x2 = ds2[m]; nt = int(n_tr[m].sum())
    b = orb15_daily().reindex(ds.index).fillna(0)[m]
    w = x[(x.index >= "2021-07-01")]
    act = x[x != 0]
    return dict(name=name, n_tr=nt, exp=float(x.sum() / nt) if nt else np.nan,
                win=float((act > 0).mean()) if len(act) else np.nan,
                sr=sharpe(x.values), nwt=nw_t(x.values), mdd=maxdd(x.values),
                sr_2107=sharpe(w.values), sr_2023=sharpe(x[x.index >= "2023-01-01"].values),
                sr_2tick=sharpe(x2.values), corr=float(np.corrcoef(x.values, b.values)[0, 1]))

def run_variant(family, name, ds, ds2, n_tr, params, rows, do_register=True):
    if do_register: register(family, name, ds, params, AGENT)
    rows.append(dev_stats(name, ds, ds2, n_tr))
