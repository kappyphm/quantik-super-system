"""Committee gates G1-G5, DSR (3 N definitions), PBO via CSCV (all trials + per family). Writes gates.json."""
import sys, os, json, pickle, glob
from itertools import combinations
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import numpy as np, pandas as pd
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from core import sharpe, nw_t, psr, dsr, maxdd, trials_matrix, OUT

HO = pd.Timestamp("2024-07-01")
T = trials_matrix(); T = T.sort_index()
dev = T[T.index < HO]
EXCL = [c for c in T if c.startswith("risk_exec__") or c.startswith("risk_decay__") or c.endswith("_1min")]
PRIM = [c for c in T if c not in EXCL]
fam = lambda c: c.split("__")[0]

# ---------------- cross-trial SR variance and N definitions
sr_dev = dev.apply(lambda s: sharpe(s.values))
V_prim = float(sr_dev[PRIM].var(ddof=1)); V_all = float(sr_dev.var(ddof=1))
def n_clusters(cols, cut=0.5):
    R = dev[cols].corr().values; Dm = np.clip(1 - R, 0, 2); np.fill_diagonal(Dm, 0)
    Z = linkage(squareform(Dm, checks=False), "average"); lab = fcluster(Z, cut, "distance")
    return int(lab.max()), dict(zip(cols, lab.tolist()))
Ncl, clmap = n_clusters(PRIM); Ncl_all, _ = n_clusters(list(T.columns))
# cluster-representative variance (one medoid = best-SR member per cluster) as a sensitivity
rep = pd.Series(clmap).groupby(pd.Series(clmap)).apply(lambda g: sr_dev[g.index].max())
V_cl = float(sr_dev[[c for c in PRIM]].groupby(pd.Series(clmap)).mean().var(ddof=1))
print(f"N_all={len(T.columns)}  excluded={len(EXCL)}  N_primary={len(PRIM)}  N_cluster(primary, avg-link, 1-rho cut 0.5)={Ncl}  N_cluster(all)={Ncl_all}")
print(f"Var[SR_ann] primary={V_prim:.3f} (sd {np.sqrt(V_prim):.3f}); all={V_all:.3f}; cluster-means={V_cl:.3f}")

# ---------------- PBO via CSCV (fast block-sum version of core.pbo_cscv, same definition)
def pbo(M, S=16):
    X = M.values; Tn = len(X) - len(X) % S; X = X[:Tn]; bl = np.array_split(np.arange(Tn), S)
    s1 = np.array([X[b].sum(0) for b in bl]); s2 = np.array([(X[b] ** 2).sum(0) for b in bl]); n = np.array([len(b) for b in bl])
    lam = []; isr = []; osr = []
    for comb in combinations(range(S), S // 2):
        m = np.zeros(S, bool); m[list(comb)] = True
        def srr(mask):
            nn = n[mask].sum(); mu = s1[mask].sum(0) / nn; var = s2[mask].sum(0) / nn - mu ** 2
            return mu / (np.sqrt(np.maximum(var, 0)) + 1e-12)
        a, b = srr(m), srr(~m); best = np.argmax(a)
        rank = (b < b[best]).sum() + 0.5 * ((b == b[best]).sum() - 1)
        w = (rank + 1) / (X.shape[1] + 1); lam.append(np.log(w / (1 - w))); isr.append(a[best]); osr.append(b[best])
    lam = np.array(lam); isr = np.array(isr) * np.sqrt(252); osr = np.array(osr) * np.sqrt(252)
    slope = float(np.polyfit(isr, osr, 1)[0])
    return dict(pbo=float((lam <= 0).mean()), n=X.shape[1], oos_sr_of_is_best_median=float(np.median(osr)),
                p_oos_loss=float((osr < 0).mean()), slope=slope)

PB = {"ALL_primary": pbo(dev[PRIM]), "ALL_111": pbo(dev)}
families = sorted(set(fam(c) for c in PRIM))
ORB = "baseline__ORB15"
FAMDEF = {}
for f in families:
    cols = [c for c in PRIM if fam(c) == f]
    if f in ("intraday_orbfilter", "risk_exit", "risk_size"):  # unfiltered / baseline-exit / unscaled ORB15 was the null option
        cols = cols + [ORB]
    if f == "intraday_pmorb": cols = cols + [ORB]
    FAMDEF[f] = cols
    if len(cols) >= 2: PB[f] = pbo(dev[cols])
for k, v in PB.items(): print(f"PBO {k:22s} n={v['n']:3d}  PBO={v['pbo']:.3f}  medianOOS_SR(IS-best)={v['oos_sr_of_is_best_median']:.2f}  slope={v['slope']:.2f}")

# ---------------- candidates
C = pickle.load(open(os.path.join(HERE, "cand.pkl"), "rb"))
CANDS = ["baseline__ORB15", "baseline__ORB30", "intraday_noisearea__NA_chk30_vwap1", "intraday_orbfilter__ORB15_NR4",
         "intraday_mim__MIM_pc1400_gtmed", "intraday_pmorb__ORB15_plus_PMaddon", "risk_size__c10_orw", "risk_size__a_orw",
         "risk_exit__c10", "structural_H4__C2_long_tuewed", "structural_H1__O4_long_trendup", "structural_H1__O9_long_intrapos_POSTHOC"]
ORBTYPE = {"baseline__ORB30", "intraday_noisearea__NA_chk30_vwap1", "intraday_orbfilter__ORB15_NR4", "intraday_pmorb__ORB15_plus_PMaddon",
           "risk_size__c10_orw", "risk_size__a_orw", "risk_exit__c10"}
FLAGS = {"structural_H4__C2_long_tuewed": "holdout contaminated (hypothesis from prior research that saw 2024-2026)",
         "structural_H1__O9_long_intrapos_POSTHOC": "post-hoc (chosen after seeing O2/O3 on DEV)"}
o_dev = C[ORB]["base"][C[ORB].index < HO]; SR_ORB = sharpe(o_dev.values)

def be_ticks(df, m):
    g = df.base[m] + df.units[m] * 0.314  # gross = net + RT cost(1 tick)
    u = df.units[m].sum(); return float((g.sum() / u - 2 * 0.057) / 0.2) if u > 0 else np.nan

rows = {}
for k in CANDS:
    df = C[k]; md = df.index < HO; mh = ~md
    x = df.base[md].values; xh = df.base[mh].values
    rho = float(np.corrcoef(x, o_dev.values)[0, 1])
    sr, t = sharpe(x), nw_t(x)
    thr = SR_ORB if k in ORBTYPE else max(1.0, rho * SR_ORB)
    thr_txt = "> ORB15 DEV SR" if k in ORBTYPE else ("> max(1, rho*SR_ORB15)" if k != ORB else ">= 1.0 (incumbent)")
    if k == ORB: thr = 1.0
    g1 = (t >= 3) and (sr > thr if k != ORB else sr >= thr)
    d_p, sr0_p = dsr(x, len(PRIM), V_prim); d_a, sr0_a = dsr(x, len(T.columns), V_all); d_c, sr0_c = dsr(x, Ncl, V_prim)
    V0 = 252.0 / len(x)   # sensitivity: pure sampling variance of an annualised SR under H0 (all trials SR=0)
    d_v0p, sr0_v0p = dsr(x, len(PRIM), V0); d_v0c, sr0_v0c = dsr(x, Ncl, V0)
    g2 = d_p >= 0.95
    f = fam(k); pf = PB.get(f, {}).get("pbo", np.nan)
    g3 = (pf < 0.2) and (PB["ALL_primary"]["pbo"] < 0.2)
    l52 = sharpe(df.lat5_t2[md].values); g4 = l52 >= 1.0
    srh, th = sharpe(xh), nw_t(xh)
    g5 = (srh > 0) and (th >= 1.5) and (srh >= 0.4 * sr)
    hy = {str(y): round(sharpe(df.base[mh][df.base[mh].index.year == y].values), 2) for y in (2024, 2025, 2026)}
    rows[k] = dict(family=f, flag=FLAGS.get(k, ""), dev_sr=sr, dev_nwt=t, dev_mdd=maxdd(x), dev_ann_pts=float(x.mean() * 252),
                   rho_orb15=rho, g1_thr=thr, g1_thr_txt=thr_txt, G1=bool(g1),
                   dsr_Nprim=d_p, sr0_Nprim=sr0_p, dsr_Nall=d_a, sr0_Nall=sr0_a, dsr_Ncl=d_c, sr0_Ncl=sr0_c, dsr_V0_Nprim=d_v0p, sr0_V0_Nprim=sr0_v0p, dsr_V0_Ncl=d_v0c, sr0_V0_Ncl=sr0_v0c, G2=bool(g2),
                   pbo_family=pf, pbo_all=PB["ALL_primary"]["pbo"], G3=bool(g3),
                   dev_sr_t2=sharpe(df.t2[md].values), dev_sr_lat5=sharpe(df.lat5[md].values), dev_sr_lat5_t2=l52, G4=bool(g4),
                   be_slip_ticks_dev=be_ticks(df, md),
                   ho_sr=srh, ho_nwt=th, ho_ratio=srh / sr if sr else np.nan, ho_sr_t2=sharpe(df.t2[mh].values),
                   ho_sr_lat5_t2=sharpe(df.lat5_t2[mh].values), ho_nwt_lat5_t2=nw_t(df.lat5_t2[mh].values),
                   ho_mdd=maxdd(xh), ho_ann_pts=float(xh.mean() * 252), ho_by_year=hy, G5=bool(g5),
                   n_ho=int(mh.sum()), n_dev=int(md.sum()),
                   act_dev=float((df.base[md] != 0).mean()))
R = pd.DataFrame(rows).T
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
num = ["dev_sr", "dev_nwt", "g1_thr", "dsr_Nprim", "sr0_Nprim", "dsr_Nall", "dsr_Ncl", "sr0_Ncl", "dsr_V0_Nprim", "sr0_V0_Nprim", "dsr_V0_Ncl", "pbo_family", "dev_sr_lat5_t2", "be_slip_ticks_dev", "ho_sr", "ho_nwt", "ho_ratio", "ho_sr_t2", "ho_sr_lat5_t2"]
print(R[num].astype(float).round(3).to_string()); print(R[["G1", "G2", "G3", "G4", "G5", "ho_by_year"]].to_string())
json.dump(dict(meta=dict(N_all=len(T.columns), N_primary=len(PRIM), excluded=EXCL, N_cluster=Ncl, N_cluster_all=Ncl_all,
                         V_prim=V_prim, V_all=V_all, V_cl=V_cl, sr_orb15_dev=SR_ORB, clusters=clmap, famdef=FAMDEF),
               pbo=PB, cands=rows, sr_dev_all={k: float(v) for k, v in sr_dev.items()}),
          open(os.path.join(HERE, "gates.json"), "w"), indent=1, default=float)
