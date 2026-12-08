"""Desk B shared engine: ORB15 entry (identical to lib/baseline.orb) with pluggable exits."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import numpy as np, pandas as pd
from core import *  # noqa

AGENT = "desk-risk"
DEV_END = pd.Timestamp("2024-07-01")
NB = 3


def dev(s):
    return s[s.index < DEV_END]


def prep():
    piv, day = panel("f1")
    C = piv["c"].ffill(axis=1)
    H, L = piv["h"].ffill(axis=1), piv["l"].ffill(axis=1)
    O = piv["o"].fillna(C.shift(1, axis=1)).fillna(C)
    V = piv["v"].fillna(0.0)
    # intraday ATR of 5-min bars: TR within session, mean over prior 14 sessions (bar-weighted)
    pc = C.shift(1, axis=1)
    tr = np.maximum(H, pc.fillna(H)) - np.minimum(L, pc.fillna(L))
    tr = tr.where(piv["c"].notna())
    trs, trn = tr.sum(axis=1), tr.notna().sum(axis=1)
    atr = (trs.rolling(14).sum() / trn.rolling(14).sum()).shift(1)
    tp = (H + L + C) / 3
    vwap = (tp * V).cumsum(axis=1) / V.cumsum(axis=1).replace(0, np.nan)
    vwap = vwap.ffill(axis=1).fillna(tp)
    return dict(piv=piv, day=day, O=O, H=H, L=L, C=C, atr=atr, vwap=vwap)


def run(P, exit="a", k=1.0, N=6, m=1.0, slip=1.0, last_entry="14:15", record_bars=False):
    """Returns trades df. Entry identical to baseline orb(). Exit types:
    a baseline OR stop; b mid-range; c ATR trail (k); d VWAP trail; e time stop N + OR stop; f target m*W + OR stop."""
    day = P["day"]; rows = []
    O, H, L, C, VW = P["O"].values, P["H"].values, P["L"].values, P["C"].values, P["vwap"].values
    atr = P["atr"].values; nlab = len(LAB)
    for i, d in enumerate(day.index):
        if day.nbars.iloc[i] < 40: continue
        o, h, l, c = O[i], H[i], L[i], C[i]
        if np.isnan(P["piv"]["h"].values[i, :NB]).any(): continue
        hi, lo = np.nanmax(h[:NB]), np.nanmin(l[:NB]); W = hi - lo; mid = (hi + lo) / 2
        if exit == "c" and np.isnan(atr[i]): continue  # warm-up (first 14 sessions)
        D = k * atr[i] * np.sqrt(12) if exit == "c" else np.nan
        pos = 0; en = None; k0 = None; ex = None; xk = None; ext = None
        for j in range(NB, nlab - 1):
            if pos == 0:
                if LAB[j] > last_entry: break
                pos = 1 if c[j] > hi else -1 if c[j] < lo else 0
                if pos:
                    en = o[j + 1]; k0 = j + 1; sig_k = j
                    ext = h[j + 1] if pos == 1 else l[j + 1]
                    # target may fill on entry bar itself
                    if exit == "f":
                        tgt = en + pos * m * W
                        if (pos == 1 and h[k0] >= tgt + TICK) or (pos == -1 and l[k0] <= tgt - TICK):
                            ex = tgt; xk = k0; break
                continue
            # j >= k0 : in position, evaluate on close of bar j
            if exit == "f":
                tgt = en + pos * m * W
                if (pos == 1 and h[j] >= tgt + TICK) or (pos == -1 and l[j] <= tgt - TICK):
                    ex = max(tgt, o[j]) if pos == 1 else min(tgt, o[j]); xk = j; break
            if exit == "c":
                ext = max(ext, h[j]) if pos == 1 else min(ext, l[j])
            if exit in ("a", "e", "f"):
                hit = (pos == 1 and c[j] < lo) or (pos == -1 and c[j] > hi)
            elif exit == "b":
                hit = (pos == 1 and c[j] < mid) or (pos == -1 and c[j] > mid)
            elif exit == "c":
                hit = (pos == 1 and c[j] < ext - D) or (pos == -1 and c[j] > ext + D)
            elif exit == "d":
                hit = (pos == 1 and c[j] < VW[i, j]) or (pos == -1 and c[j] > VW[i, j])
            if exit == "e" and not hit and j == k0 + N - 1:
                hit = pos * (c[j] - en) <= 0
            if hit:
                ex = o[j + 1]; xk = j + 1; break
        if pos == 0 or en is None: continue
        if ex is None: ex = c[-1]; xk = nlab
        rows.append((d, pos, en, ex, sig_k, k0, xk, W))
    t = pd.DataFrame(rows, columns=["date", "dir", "entry", "exit", "sig_k", "k0", "xk", "W"])
    t["gross"] = t.dir * (t.exit - t.entry)
    t["pnl_pts"] = t.gross - rt_cost(slip)
    return t


def cvar(x, q=0.05):
    x = np.sort(np.asarray(x, float)); n = max(1, int(np.floor(q * len(x))))
    return float(x[:n].mean())


def stats(name, ds, trades=None, base=None):
    """DEV-only stats per protocol."""
    x = dev(ds); r = dict(name=name)
    if trades is not None:
        tt = trades[trades.date < DEV_END]
        r.update(n=len(tt), exp=tt.pnl_pts.mean(), win=(tt.pnl_pts > 0).mean())
    r.update(sr=sharpe(x.values), nwt=nw_t(x.values), mdd=maxdd(x.values), cvar5=cvar(x.values),
             worst=float(x.min()), sr_2107=sharpe(x[x.index >= "2021-07-01"].values))
    if base is not None:
        b = dev(base); r["corr"] = float(np.corrcoef(x.values, b.reindex(x.index).values)[0, 1])
        # risk-matched to baseline DEV stdev
        s = b.std() / x.std(); r.update(mdd_rm=maxdd(x.values * s), cvar_rm=cvar(x.values * s), worst_rm=float(x.min() * s))
    return r


def fmt(rows):
    df = pd.DataFrame(rows).set_index("name")
    return df.round(3).to_string()


def baseline_series(P):
    t = run(P, "a"); return t, daily_series(t, P["day"].index)
