"""Committee: rebuild each candidate from the desks' code (no re-tuning), verify it reproduces the registered
series, and derive execution variants: 2-tick, 5-min latency (one 5-min bar later fill = 1-min open at T+5),
5-min latency + 2 ticks, and daily round-trip units (for the cost-shock Monte Carlo).
Output: cand.pkl {key: DataFrame(index=sessions, cols=[base, t2, lat5, lat5_t2, units])}."""
import sys, os, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "lib")); sys.path.insert(0, os.path.join(ROOT, "desks", "intraday"))
import numpy as np, pandas as pd
from core import *
from core import LAB, rt_cost, TICK, HOLD
import engine as E

piv, day = panel("f1"); days = day.index; N = len(days); NL = len(LAB); IX = {l: i for i, l in enumerate(LAB)}
O, H, L, C, V = E.arrays(piv)
valid = day.nbars.values >= 40
PC = day.close.shift(1).values; ROLL = day.roll.values; OPEN = O[:, 0]
DT = rt_cost(2.0) - rt_cost(1.0)

def reg(key):
    return pd.read_csv(f"{OUT}/trials/{key}.csv", index_col=0, parse_dates=True).pnl.reindex(days).fillna(0.0)

def pos_daily(P, slip):
    d, _ = E.pos_pnl(P, O, C, slip); return np.where(valid, d, 0.0)

def units(P):
    P = np.nan_to_num(P); Pz = np.concatenate([np.zeros((N, 1)), P, np.zeros((N, 1))], axis=1)
    return np.where(valid, np.abs(np.diff(Pz, axis=1)).sum(1) / 2, 0.0)

def lag1(P):
    Q = np.zeros_like(P); Q[:, 1:] = P[:, :-1]; return Q

def from_P(P):
    return pd.DataFrame(dict(base=pos_daily(P, 1), t2=pos_daily(P, 2), lat5=pos_daily(lag1(P), 1),
                             lat5_t2=pos_daily(lag1(P), 2), units=units(P)), index=days)

def P_from_trades(t, ie="ie", ix="ix", w=None):
    P = np.zeros((N, NL)); pos = {d: i for i, d in enumerate(days)}
    ww = np.ones(len(t)) if w is None else w
    for (d, dr, a, b), wi in zip(t[["date", "dir", ie, ix]].itertuples(index=False), ww):
        P[pos[d], int(a):int(b)] += dr * wi
    return P

out = {}
# ---------------- baseline ORB15 / ORB30 (orb_gen == lib/baseline.orb)
def orb_lib(nb):
    """lib/baseline.orb verbatim, returning fill bar indices."""
    rows = []
    for i, d in enumerate(days):
        if day.nbars.iloc[i] < 40: continue
        h, l, c = H[i], L[i], C[i]
        if np.isnan(h[:nb]).any(): continue
        hi, lo = np.nanmax(h[:nb]), np.nanmin(l[:nb]); pos = 0
        for k in range(nb, NL - 1):
            if pos == 0:
                if LAB[k] > "14:15": break
                pos = 1 if c[k] > hi else -1 if c[k] < lo else 0
                if pos: ie = k + 1
            elif (pos == 1 and c[k] < lo) or (pos == -1 and c[k] > hi):
                rows.append((d, pos, ie, k + 1)); pos = 9; break
        if pos in (1, -1): rows.append((d, pos, ie, NL))
    return pd.DataFrame(rows, columns=["date", "dir", "ie", "ix"])
for nb, nm in [(3, "baseline__ORB15"), (6, "baseline__ORB30")]:
    out[nm] = from_P(P_from_trades(orb_lib(nb)))

# ---------------- intraday: noise area (verbatim from desks/intraday/research.py)
mv = np.abs(C / OPEN[:, None] - 1); mv[~valid] = np.nan
mvv = pd.DataFrame(mv[valid]).rolling(14, min_periods=14).mean().shift(1)
sig = np.full_like(mv, np.nan); sig[valid] = mvv.values
pcx = np.where(ROLL | np.isnan(PC), OPEN, PC)
UB = np.maximum(OPEN, pcx)[:, None] * (1 + sig); LB = np.minimum(OPEN, pcx)[:, None] * (1 - sig)
tp = (H + L + C) / 3; VW = np.cumsum(tp * V, axis=1) / np.maximum(np.cumsum(V, axis=1), 1e-9)
LAST_ENTRY = E.LAST_ENTRY
def noise_area(check, vwap):
    P = np.zeros((N, NL)); cur = np.zeros(N)
    for k in range(NL - 1):
        mm = int(LAB[k][3:])
        if (mm + 5) % check == 0:
            c = C[:, k]; ub = UB[:, k]; lb = LB[:, k]
            ls = np.maximum(ub, VW[:, k]) if vwap else ub
            ss = np.minimum(lb, VW[:, k]) if vwap else lb
            can = k <= LAST_ENTRY; new = cur.copy()
            xl = (cur == 1) & (c < ls); xs = (cur == -1) & (c > ss)
            new[xl] = np.where(can & (c[xl] < lb[xl]), -1, 0)
            new[xs] = np.where(can & (c[xs] > ub[xs]), 1, 0)
            fl = (cur == 0)
            if can: new[fl & (c > ub)] = 1; new[fl & (c < lb)] = -1
            new[np.isnan(ub)] = 0; cur = new
        P[:, k + 1] = cur
    return P
out["intraday_noisearea__NA_chk30_vwap1"] = from_P(noise_area(30, True))

# ---------------- intraday: ORB15 NR4
rng_d = np.nanmax(H, 1) - np.nanmin(L, 1); vi = np.where(valid)[0]
def nr(n):
    o = np.zeros(N, bool)
    for j in range(n, len(vi)):
        win = rng_d[vi[j - n:j]]; o[vi[j]] = win[-1] <= win.min()
    return o
out["intraday_orbfilter__ORB15_NR4"] = from_P(P_from_trades(E.orb_gen(piv, day, keep=nr(4))))

# ---------------- intraday: MIM pc1400 gtmed
r14 = C[:, IX["13:55"]] / PC - 1; r14[ROLL] = np.nan
med = pd.Series(np.abs(r14)).rolling(60, min_periods=40).median().shift(1).values
s_ = np.nan_to_num(np.sign(np.where(np.abs(r14) > med, r14, np.nan)))
P = np.zeros((N, NL)); P[:, IX["14:00"]:] = s_[:, None]
out["intraday_mim__MIM_pc1400_gtmed"] = from_P(P)

# ---------------- intraday: ORB15 + PM add-on
tp1 = E.orb_gen(piv, day, s0=IX["13:00"]); tm1 = E.orb_gen(piv, day)
mx = tm1.set_index("date").ix
m = mx.reindex(tp1.date).values; ta1 = tp1[np.isnan(m) | (m <= tp1.ie.values)]
out["intraday_pmorb__ORB15_plus_PMaddon"] = from_P(P_from_trades(pd.concat([tm1, ta1])))
out["intraday_pmorb__PMORB_addon_leg"] = from_P(P_from_trades(ta1))

# ---------------- risk desk: exits a/c10 + inverse OR-width sizing
os.chdir(os.path.join(ROOT, "desks", "risk")); sys.path.insert(0, os.path.join(ROOT, "desks", "risk"))
import common as RC
RP = RC.prep()
hi = piv["h"][LAB[:3]].max(axis=1); lo = piv["l"][LAB[:3]].min(axis=1); Wd = hi - lo
orw = (Wd.rolling(60, min_periods=20).median().shift(1) / Wd).clip(upper=2.0).fillna(1.0)
ta = RC.run(RP, "a"); tc = RC.run(RP, "c", k=1.0)
out["risk_exit__c10"] = from_P(P_from_trades(tc, "k0", "xk"))
out["risk_size__a_orw"] = from_P(P_from_trades(ta, "k0", "xk", orw.reindex(ta.date).values))
out["risk_size__c10_orw"] = from_P(P_from_trades(tc, "k0", "xk", orw.reindex(tc.date).values))
os.chdir(HERE)

# ---------------- structural: overnight O4 / O9 and calendar C2
sys.path.remove(os.path.join(ROOT, "desks", "risk")); del sys.modules["common"]
sys.path.insert(0, os.path.join(ROOT, "desks", "structural"))
import h1_overnight as H1, h3_carry as H3, common as SC
df, ok = H1.build()
o905 = piv["o"]["09:05"].fillna(piv["c"]["09:00"])
nxt905 = o905.shift(-1)
def overnight(mask):
    t = df[mask].copy(); t["date"] = t.xd
    g = t.x - t.e; nn = HOLD * t.nights
    gl = nxt905.reindex(t.index).values - day.close.reindex(t.index).values   # 5-min late: ATC entry, 09:05 exit
    cols = dict(base=g - rt_cost(1) - nn, t2=g - rt_cost(2) - nn, lat5=gl - rt_cost(1) - nn, lat5_t2=gl - rt_cost(2) - nn)
    res = {k: daily_series(t.assign(pnl_pts=v), days) for k, v in cols.items()}
    res["units"] = daily_series(t.assign(pnl_pts=1.0), days)
    return pd.DataFrame(res)
out["structural_H1__O4_long_trendup"] = overnight(ok & (df.trend > 0))
out["structural_H1__O9_long_intrapos_POSTHOC"] = overnight(ok & (df.intr > 0))

nd = pd.Series(days, index=days).shift(-1).dt.day_of_week
pC2 = 1.0 * nd.isin([1, 2])
def cal_pnl(pos, mark, start, slip):
    pos = pos.fillna(0.0); seg = mark.shift(-1) - start
    nights = (pd.Series(days, index=days).shift(-1) - pd.Series(days, index=days)).dt.days
    prev = pos.shift(1).fillna(0.0); tu = (pos - prev).abs(); tu[SC.EXPIRY] = (prev.abs() + pos.abs())[SC.EXPIRY]
    pnl = (pos * seg - tu * rt_cost(slip) / 2 - pos.abs() * HOLD * nights).shift(1).fillna(0.0)
    return pnl.fillna(0.0), (tu / 2).shift(1).fillna(0.0)
mk, st0 = H3.marks()
mkl = day.close.copy(); stl = mkl.copy(); stl[SC.EXPIRY] = SC.day2.close[SC.EXPIRY]   # 5-min late: ATC fills
b1, u = cal_pnl(pC2, mk, st0, 1); b2, _ = cal_pnl(pC2, mk, st0, 2)
l1, _ = cal_pnl(pC2, mkl, stl, 1); l2, _ = cal_pnl(pC2, mkl, stl, 2)
out["structural_H4__C2_long_tuewed"] = pd.DataFrame(dict(base=b1, t2=b2, lat5=l1, lat5_t2=l2, units=u))

# ---------------- verify reproduction of registered series
print(f"{'key':45s} max|diff| full  corr")
for k, d in out.items():
    r = reg(k); diff = (d.base - r).abs().max()
    print(f"{k:45s} {diff:10.4f}  {np.corrcoef(d.base, r)[0,1]:.5f}")
pickle.dump(out, open(os.path.join(HERE, "cand.pkl"), "wb"))
