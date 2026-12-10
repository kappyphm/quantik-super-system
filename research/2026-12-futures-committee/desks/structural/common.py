"""Desk C (structural) shared helpers. DEV-only printing."""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import numpy as np, pandas as pd
from core import *
from baseline import orb

DEV_END = pd.Timestamp("2024-07-01"); AGENT = "desk-structural"
piv, day = panel("f1"); piv2, day2 = panel("f2")
DAYS = day.index
day2 = day2.reindex(DAYS); piv2 = {k: v.reindex(DAYS) for k, v in piv2.items()}
EXPIRY = day.roll.shift(-1, fill_value=False)  # session that is expiry day (next session is roll)

_orb = None
def orb15():
    global _orb
    if _orb is None:
        _orb = daily_series(orb(piv, day, 3), DAYS)
    return _orb

def px(lab, kind="o", tag="f1"):
    P = piv if tag == "f1" else piv2
    return P[kind][lab]

def prev_close_adj():
    """Previous session ATC close of the contract that is front today (F2 close on roll days)."""
    pc = day.close.shift(1)
    pc[day.roll] = day2.close.shift(1)[day.roll]
    return pc

def adj_ret():
    """Roll-adjusted close-to-close (ATC) return of the front contract."""
    return day.close / prev_close_adj() - 1

def f2_o1425():
    o = piv2["o"]["14:25"]
    return o.fillna(piv2["c"].loc[:, :"14:20"].ffill(axis=1).iloc[:, -1])

def nights(a, b):
    return (b - a).days

def dev_stats(name, ds, trades=None):
    d = ds[ds.index < DEV_END]
    x = d.values
    o = orb15()[orb15().index < DEV_END]
    td = trades[trades.date < DEV_END] if trades is not None and len(trades) else None
    r = dict(name=name,
             n=int(len(td)) if td is not None else int((d != 0).sum()),
             exp=float(td.pnl_pts.mean()) if td is not None and len(td) else np.nan,
             win=float((td.pnl_pts > 0).mean()) if td is not None and len(td) else np.nan,
             SR=sharpe(x), NWt=nw_t(x), maxDD=maxdd(x),
             SR_2107=sharpe(d[d.index >= "2021-07-01"].values),
             corr=float(np.corrcoef(x, o.reindex(d.index).values)[0, 1]) if np.std(x) > 0 else np.nan)
    return r

def run(family, name, ds, params, trades=None, results=None):
    """Register full-sample series (counts toward N) and return DEV-only stats."""
    register(family, name, ds.reindex(DAYS, fill_value=0.0), params, AGENT)
    r = dev_stats(name, ds.reindex(DAYS, fill_value=0.0), trades)
    if results is not None: results.append(r)
    return r

def table(results):
    df = pd.DataFrame(results).set_index("name")
    return df.round(3)
