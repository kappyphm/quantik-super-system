"""Desk A: runs all 25 pre-declared variants (grid.py), registers each (1-tick), prints DEV stats only."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

piv, day = panel("f1"); days = day.index; N = len(days)
O, H, L, C, V = arrays(piv)
valid = (day.nbars.values >= 40)
PC = day.close.shift(1).values; ROLL = day.roll.values
OPEN = O[:, 0]
rows = []
REG = "--dry" not in sys.argv

def emit(fam, name, P_fn, params):
    P = P_fn(); d1, ne = pos_pnl(P, O, C, 1.0); d2, _ = pos_pnl(P, O, C, 2.0)
    ds = pd.Series(np.where(valid, d1, 0), days); ds2 = pd.Series(np.where(valid, d2, 0), days)
    run_variant(fam, name, ds, ds2, pd.Series(np.where(valid, ne, 0), days), params, rows, REG)

def emit_trades(fam, name, t1, t2, params):
    ds = daily_series(t1, days); ds2 = daily_series(t2, days)
    nt = t1.groupby("date").size().reindex(days, fill_value=0) if len(t1) else pd.Series(0, days)
    run_variant(fam, name, ds, ds2, nt, params, rows, REG)

# ---------------------------------------------------------------- H1 noise area
mv = np.abs(C / OPEN[:, None] - 1)
mv[~valid] = np.nan
sig = pd.DataFrame(mv).rolling(14, min_periods=14).mean().shift(1).values  # prior 14 valid-ish sessions
# use only valid sessions in the rolling window
mvv = pd.DataFrame(mv[valid]).rolling(14, min_periods=14).mean().shift(1)
sig = np.full_like(mv, np.nan); sig[valid] = mvv.values
pcx = np.where(ROLL | np.isnan(PC), OPEN, PC)
UB = np.maximum(OPEN, pcx)[:, None] * (1 + sig); LB = np.minimum(OPEN, pcx)[:, None] * (1 - sig)
tp = (H + L + C) / 3; VW = np.cumsum(tp * V, axis=1) / np.maximum(np.cumsum(V, axis=1), 1e-9)

def noise_area(check, vwap):
    def f():
        P = np.zeros((N, NL)); cur = np.zeros(N)
        for k in range(NL - 1):
            mm = int(LAB[k][3:]); 
            if (mm + 5) % check == 0:
                c = C[:, k]; ub = UB[:, k]; lb = LB[:, k]
                ls = np.maximum(ub, VW[:, k]) if vwap else ub
                ss = np.minimum(lb, VW[:, k]) if vwap else lb
                can = k <= LAST_ENTRY
                new = cur.copy()
                xl = (cur == 1) & (c < ls); xs = (cur == -1) & (c > ss)
                new[xl] = np.where(can & (c[xl] < lb[xl]), -1, 0)
                new[xs] = np.where(can & (c[xs] > ub[xs]), 1, 0)
                fl = (cur == 0)
                if can: new[fl & (c > ub)] = 1; new[fl & (c < lb)] = -1
                new[np.isnan(ub)] = 0
                cur = new
            P[:, k + 1] = cur
        return P
    return f

for chk in (15, 30):
    for vw in (True, False):
        emit("intraday_noisearea", f"NA_chk{chk}_vwap{int(vw)}", noise_area(chk, vw), dict(check=chk, vwap=vw, lookback=14))

# ---------------------------------------------------------------- H2 ORB15 filters
w = np.nanmax(H[:, :3], 1) - np.nanmin(L[:, :3], 1)
rng_d = np.nanmax(H, 1) - np.nanmin(L, 1)
def trail(x, n, fn):
    s = pd.Series(np.where(valid, x, np.nan)); out = np.full(N, np.nan)
    sv = s[valid]; r = getattr(sv.rolling(n, min_periods=n), fn)().shift(1); out[valid] = r.values; return out
w_rel = w / trail(w, 20, "median")
orv = V[:, :3].sum(1); rv = orv / trail(orv, 14, "mean")
atr = trail(rng_d, 14, "mean"); gap = np.abs(OPEN - PC) / atr; gap[ROLL] = np.nan
prev_rng = np.full(N, np.nan); vi = np.where(valid)[0]; prev_rng[vi[1:]] = rng_d[vi[:-1]]
def nr(n, wide=False):
    out = np.zeros(N, bool)
    for j in range(n, len(vi)):
        win = rng_d[vi[j - n:j]]
        out[vi[j]] = (win[-1] >= win.max()) if wide else (win[-1] <= win.min())
    return out
filters = {
    "ORB15_wrel_le0.75": w_rel <= 0.75, "ORB15_wrel_le1.0": w_rel <= 1.0, "ORB15_wrel_ge1.33": w_rel >= 1.33,
    "ORB15_rvol_ge1.0": rv >= 1.0, "ORB15_rvol_ge1.5": rv >= 1.5, "ORB15_rvol_ge2.0": rv >= 2.0,
    "ORB15_gap_le0.10": gap <= 0.10, "ORB15_gap_ge0.10": gap >= 0.10, "ORB15_gap_ge0.25": gap >= 0.25,
    "ORB15_NR4": nr(4), "ORB15_NR7": nr(7), "ORB15_WR4": nr(4, True)}
for nm, keep in filters.items():
    emit_trades("intraday_orbfilter", nm, orb_gen(piv, day, keep=keep), orb_gen(piv, day, keep=keep, slip=2.0), dict(filter=nm))

# ---------------------------------------------------------------- H3 market intraday momentum
def window_pos(sig_, k_in):
    def f():
        P = np.zeros((N, NL)); s = np.nan_to_num(np.sign(sig_)); P[:, k_in:] = s[:, None]; return P
    return f
r14 = C[:, IX["13:55"]] / PC - 1; r14[ROLL] = np.nan
ar = pd.Series(np.abs(r14))
med = ar.rolling(60, min_periods=40).median().shift(1).values
q67 = ar.rolling(60, min_periods=40).quantile(0.67).shift(1).values
for nm, s_ in [("MIM_pc1400_all", r14), ("MIM_pc1400_gtmed", np.where(np.abs(r14) > med, r14, np.nan)),
               ("MIM_pc1400_gtq67", np.where(np.abs(r14) > q67, r14, np.nan))]:
    emit("intraday_mim", nm, window_pos(s_, IX["14:00"]), dict(signal="PC->14:00", hold="14:00-14:25"))
fh1 = C[:, IX["09:55"]] / OPEN - 1
fh2 = C[:, IX["09:55"]] / PC - 1; fh2[ROLL] = np.nan
am = C[:, IX["11:25"]] / OPEN - 1
for nm, s_ in [("MIM_O1000_pm", fh1), ("MIM_PC1000_pm", fh2), ("MIM_Oam_pm", am)]:
    emit("intraday_mim", nm, window_pos(s_, IX["13:00"]), dict(signal=nm, hold="13:00-14:25"))

# ---------------------------------------------------------------- H4 index confirmation
ip, _ = panel("idx")
ic = ip["c"].reindex(index=days).ffill(axis=1).values
ih = ip["h"].reindex(index=days).values; il = ip["l"].reindex(index=days).values; io = ip["o"].reindex(index=days).values
k15 = IX["09:15"]; ihi = ih[:, k15]; ilo = il[:, k15]; iop = io[:, k15]
has = ~np.isnan(ihi) & (ip["c"].reindex(index=days).notna().sum(1).values >= 40)
cl_i = ic > ihi[:, None]; cs_i = ic < ilo[:, None]
cl_ii = ic > iop[:, None]; cs_ii = ic < iop[:, None]
for nm, cl, cs, mode in [("ORB15_idx_concurrentOR", cl_i, cs_i, "concurrent"),
                         ("ORB15_idx_concurrentOpen", cl_ii, cs_ii, "concurrent"),
                         ("ORB15_idx_firstOR", cl_i, cs_i, "first")]:
    emit_trades("intraday_orbidx", nm, orb_gen(piv, day, keep=has, conf_l=cl, conf_s=cs, mode=mode),
                orb_gen(piv, day, keep=has, conf_l=cl, conf_s=cs, mode=mode, slip=2.0), dict(mode=mode, conf=nm))
# reference (not a variant: baseline restricted to idx-available days, for a like-for-like comparison)
t_ref = orb_gen(piv, day, keep=has); t_ref2 = orb_gen(piv, day, keep=has, slip=2.0)
_rows_ref = []; ds = daily_series(t_ref, days)
_rows_ref.append(dev_stats("ref_ORB15_idxdays", ds, daily_series(t_ref2, days), t_ref.groupby("date").size().reindex(days, fill_value=0)))
tb = orb_gen(piv, day); tb2 = orb_gen(piv, day, slip=2.0)
_rows_ref.append(dev_stats("ref_ORB15", daily_series(tb, days), daily_series(tb2, days), tb.groupby("date").size().reindex(days, fill_value=0)))

# ---------------------------------------------------------------- H5 afternoon ORB
s0 = IX["13:00"]
tp1 = orb_gen(piv, day, s0=s0); tp2 = orb_gen(piv, day, s0=s0, slip=2.0)
emit_trades("intraday_pmorb", "PMORB_standalone", tp1, tp2, dict(range="13:00-13:15"))
mx = orb_gen(piv, day).set_index("date").ix
def addon(t):
    m = mx.reindex(t.date).values
    return t[np.isnan(m) | (m <= t.ie.values)]
ta1, ta2 = addon(tp1), addon(tp2)
emit_trades("intraday_pmorb", "PMORB_addon_leg", ta1, ta2, dict(range="13:00-13:15", cond="morning flat"))
tm1 = orb_gen(piv, day); tm2 = orb_gen(piv, day, slip=2.0)
emit_trades("intraday_pmorb", "ORB15_plus_PMaddon", pd.concat([tm1, ta1]), pd.concat([tm2, ta2]), dict(combo="ORB15+PMaddon"))

# ---------------------------------------------------------------- H6 TORB fallback
lr = np.diff(np.log(np.concatenate([OPEN[:, None], C[:, :3]], axis=1)), axis=1)
rvar = (lr ** 2).sum(1) / 15.0
keep6 = (rv >= 1.0) & (rvar >= trail(rvar, 14, "median"))
emit_trades("intraday_torb", "TORB_fallback", orb_gen(piv, day, keep=keep6), orb_gen(piv, day, keep=keep6, slip=2.0),
            dict(rv15_min=1.0, rvar_vs_14d_median=1.0))

df = pd.DataFrame(rows + _rows_ref).set_index("name")
pd.set_option("display.width", 220)
if not REG:
    print(df[["n_tr"]].T.to_string()); sys.exit()
print(df.round(3).to_string())
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dev_results.csv"))
