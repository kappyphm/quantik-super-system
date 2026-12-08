"""Portfolios (weights fixed on DEV, inverse DEV volatility, ORB sleeve = 1 contract) evaluated once on the holdout,
and stationary block bootstrap Monte Carlo (mean block 10, 5,000 one-year paths) of DEV daily P&L. Writes pmc.json."""
import sys, os, json, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import numpy as np, pandas as pd
from core import sharpe, nw_t, maxdd, dsr, MULT, TICK
HO = pd.Timestamp("2024-07-01")
C = pickle.load(open(os.path.join(HERE, "cand.pkl"), "rb")); G = json.load(open(os.path.join(HERE, "gates.json")))
NP, V = G["meta"]["N_primary"] + 2, G["meta"]["V_prim"]; NCL = G["meta"]["N_cluster"] + 2; SR_ORB = G["meta"]["sr_orb15_dev"]

PORTS = {"P1_c10orw_plus_C2": ["risk_size__c10_orw", "structural_H4__C2_long_tuewed"],
         "P2_c10orw_plus_PMaddonleg": ["risk_size__c10_orw", "intraday_pmorb__PMORB_addon_leg"]}
port = {}; prow = {}
for nm, legs in PORTS.items():
    sd = {k: C[k].base[C[k].index < HO].std() for k in legs}
    w = {k: sd[legs[0]] / sd[k] for k in legs}            # inverse DEV vol, first (ORB) sleeve = 1
    df = sum(C[k][["base", "t2", "lat5", "lat5_t2", "units"]] * w[k] for k in legs); port[nm] = df
    md = df.index < HO; x = df.base[md].values; xh = df.base[~md].values
    rho = float(np.corrcoef(C[legs[0]].base[md], C[legs[1]].base[md])[0, 1])
    d_p, _ = dsr(x, NP, V); d_c, _ = dsr(x, NCL, V); d_v0, _ = dsr(x, NP, 252 / len(x))
    sr, srh = sharpe(x), sharpe(xh)
    prow[nm] = dict(legs=legs, weights=w, dev_corr=rho, dev_sr=sr, dev_nwt=nw_t(x), dev_mdd=maxdd(x), dev_ann_pts=float(x.mean() * 252),
                    dsr_Nprim=d_p, dsr_Ncl=d_c, dsr_V0=d_v0, dev_sr_lat5_t2=sharpe(df.lat5_t2[md].values),
                    G1=bool(nw_t(x) >= 3 and sr > SR_ORB), G2=bool(d_p >= 0.95), G4=bool(sharpe(df.lat5_t2[md].values) >= 1),
                    ho_sr=srh, ho_nwt=nw_t(xh), ho_ratio=srh / sr, ho_sr_t2=sharpe(df.t2[~md].values),
                    ho_sr_lat5_t2=sharpe(df.lat5_t2[~md].values), ho_mdd=maxdd(xh), ho_ann_pts=float(xh.mean() * 252),
                    ho_by_year={str(y): round(sharpe(df.base[~md][df.base[~md].index.year == y].values), 2) for y in (2024, 2025, 2026)},
                    G5=bool(srh > 0 and nw_t(xh) >= 1.5 and srh >= 0.4 * sr))
    print(nm, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in prow[nm].items()}, default=str))

# ---------------- Monte Carlo
def boot_idx(n, paths=5000, L=252, block=10, seed=7):
    rng = np.random.default_rng(seed); idx = np.empty((paths, L), int)
    start = rng.integers(n, size=(paths, L)); new = rng.random((paths, L)) < 1 / block; new[:, 0] = True
    for j in range(L):
        idx[:, j] = np.where(new[:, j], start[:, j], (idx[:, j - 1] + 1) % n if j else start[:, j])
    return idx
def path_stats(X):
    sr = X.mean(1) / X.std(1, ddof=1) * np.sqrt(252); tot = X.sum(1)
    c = np.cumsum(X, 1); dd = (c - np.maximum.accumulate(np.maximum(c, 0), axis=1)).min(1)
    return sr, tot, dd
MCSET = ["baseline__ORB15", "risk_size__c10_orw", "risk_size__a_orw", "intraday_pmorb__ORB15_plus_PMaddon", "risk_exit__c10",
         "structural_H4__C2_long_tuewed"]
mc = {}
for nm in MCSET + list(PORTS):
    df = C[nm] if nm in C else port[nm]; d = df[df.index < HO]
    idx = boot_idx(len(d)); X = d.base.values[idx]; Xs = (d.base - 2 * TICK * d.units).values[idx]   # +1 tick per side
    Xl = d.lat5_t2.values[idx]
    out = {}
    for tag, M in (("base", X), ("cost_shock_+1tick", Xs), ("lat5_2tick", Xl)):
        sr, tot, dd = path_stats(M)
        out[tag] = dict(sr_p5=float(np.percentile(sr, 5)), sr_p50=float(np.median(sr)), sr_p95=float(np.percentile(sr, 95)),
                        p_losing_year=float((tot < 0).mean()), ann_pts_p50=float(np.median(tot)),
                        dd95_pts=float(np.percentile(dd, 5)), dd95_vnd=float(np.percentile(dd, 5) * MULT),
                        dd_p50_pts=float(np.median(dd)))
    mc[nm] = out
    b, s = out["base"], out["cost_shock_+1tick"]
    print(f"{nm:40s} SR1y p5/p50/p95 {b['sr_p5']:.2f}/{b['sr_p50']:.2f}/{b['sr_p95']:.2f} Ploss {b['p_losing_year']:.3f} DD95 {b['dd95_pts']:.0f}pt "
          f"({b['dd95_vnd']/1e6:.1f}m VND) | +1tick: SR50 {s['sr_p50']:.2f} Ploss {s['p_losing_year']:.3f} DD95 {s['dd95_pts']:.0f} | lat5+2t SR50 {out['lat5_2tick']['sr_p50']:.2f} Ploss {out['lat5_2tick']['p_losing_year']:.3f}")
json.dump(dict(portfolios=prow, mc=mc), open(os.path.join(HERE, "pmc.json"), "w"), indent=1, default=float)
