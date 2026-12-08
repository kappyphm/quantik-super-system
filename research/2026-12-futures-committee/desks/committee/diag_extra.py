"""Extra committee diagnostics: paired holdout difference vs ORB15 (NW t), within-ORB-cluster DSR, trade counts."""
import sys, os, json, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import numpy as np, pandas as pd
from core import sharpe, nw_t, dsr, trials_matrix
HO = pd.Timestamp("2024-07-01")
C = pickle.load(open(os.path.join(HERE, "cand.pkl"), "rb")); G = json.load(open(os.path.join(HERE, "gates.json")))
o = C["baseline__ORB15"].base; res = {}
for k in ["risk_size__c10_orw", "risk_size__a_orw", "risk_exit__c10", "intraday_pmorb__ORB15_plus_PMaddon", "intraday_noisearea__NA_chk30_vwap1", "intraday_orbfilter__ORB15_NR4", "baseline__ORB30"]:
    x = C[k].base; s = x.std() / o.std() if False else 1.0
    d_dev = (x - o)[x.index < HO]; d_ho = (x - o)[x.index >= HO]
    res[k] = dict(diff_dev_ann=float(d_dev.mean() * 252), diff_dev_nwt=nw_t(d_dev.values), diff_ho_ann=float(d_ho.mean() * 252), diff_ho_nwt=nw_t(d_ho.values))
    print(f"{k:42s} vs ORB15: DEV +{res[k]['diff_dev_ann']:.0f} pts/yr (NW t {res[k]['diff_dev_nwt']:.2f}) | HOLDOUT {res[k]['diff_ho_ann']:+.0f} pts/yr (NW t {res[k]['diff_ho_nwt']:.2f})")
T = trials_matrix(); dev = T[T.index < HO]
cl = G["meta"]["clusters"]; orbc = cl["baseline__ORB15"]; mem = [k for k, v in cl.items() if v == orbc]
srs = dev[mem].apply(lambda s: sharpe(s.values)); Vc = float(srs.var(ddof=1))
print(f"ORB cluster: {len(mem)} members, SR mean {srs.mean():.2f}, var {Vc:.3f}")
for k in ["risk_size__c10_orw", "risk_size__a_orw", "intraday_pmorb__ORB15_plus_PMaddon", "risk_exit__c10"]:
    x = C[k].base[C[k].index < HO].values; d, s0 = dsr(x, len(mem), Vc); res[k]["dsr_orbcluster"] = d; res[k]["sr0_orbcluster"] = s0
    print(f"  {k:40s} DSR(N={len(mem)}, V_orbcluster) = {d:.3f} (SR0* {s0:.2f})")
for k, df in C.items():
    print(f"{k:42s} active days DEV {(df.base[df.index<HO]!=0).sum():5d} HO {(df.base[df.index>=HO]!=0).sum():4d}  RT units HO {df.units[df.index>=HO].sum():.0f}")
json.dump(dict(paired=res, orb_cluster=dict(members=mem, V=Vc)), open(os.path.join(HERE, "diag_extra.json"), "w"), indent=1)
