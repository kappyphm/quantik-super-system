"""S13: realized higher moments (realized skewness / signed jump variation) from 5-min VN30F1M bars.

Daily features from intraday 5-min log returns r_i of session d (close-to-close inside the session,
the 14:45 ATC print included, the overnight gap excluded):
  RV  = sum r^2,  RS+ = sum r^2 1{r>0},  RS- = sum r^2 1{r<0}
  RSJ = (RS+ - RS-) / RV        relative signed jump variation (Bollerslev, Li & Zhao 2020)
  RSK = sqrt(N) sum r^3 / RV^1.5  realized skewness (Amaya et al. 2015)
  RKU, BNS jump share max(RV-BV,0)/RV are computed for the research table only.
Rule (time series, one asset): contrarian on the moment signal, position decided at the ATC of d and
held from the open of d+1 to the open of d+2 via vnf.daily_to_bars.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

PARAMS = dict(signal="rsj", span=1, mode="sign", thr=0.0, vol_target=None, max_pos=2.0)


def daily_features(bars: pd.DataFrame) -> pd.DataFrame:
    b = bars
    full = b.groupby("date").atc.any()
    lc = np.log(b.c.values)
    dates = b.date.values
    same = np.r_[False, dates[1:] == dates[:-1]]
    r = np.where(same, np.r_[np.nan, np.diff(lc)], np.nan)
    x = pd.DataFrame({"r": r, "date": dates}).dropna()
    x["r2"] = x.r ** 2
    x["r3"] = x.r ** 3
    x["r4"] = x.r ** 4
    x["rp"] = np.where(x.r > 0, x.r2, 0.0)
    x["ar"] = x.r.abs()
    x["ar_lag"] = x.groupby("date").ar.shift(1)
    x["bvp"] = x.ar * x.ar_lag
    g = x.groupby("date")
    f = pd.DataFrame({"n": g.size(), "rv": g.r2.sum(), "s3": g.r3.sum(), "s4": g.r4.sum(),
                      "rsp": g.rp.sum(), "bv": g.bvp.sum() * np.pi / 2})
    f["rsm"] = f.rv - f.rsp
    rv = f.rv.replace(0, np.nan)
    f["rsj"] = (f.rsp - f.rsm) / rv
    f["rsk"] = np.sqrt(f.n) * f.s3 / rv ** 1.5
    f["rku"] = f.n * f.s4 / rv ** 2
    f["jump"] = np.maximum(f.rv - f.bv, 0) / rv
    f = f[full.reindex(f.index).fillna(False).values]
    return f


def make_positions(signal="rsj", span=1, mode="sign", thr=0.0, vol_target=None, max_pos=2.0):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        f = daily_features(b)
        s = f[signal].ewm(span=span, adjust=False).mean() if span > 1 else f[signal]
        s = s.fillna(0.0)
        if mode == "sign":
            p = -np.sign(s) * (s.abs() > thr)
        elif mode == "z":  # expanding (past-only) standardisation, clipped
            mu = s.expanding(60).mean()
            sd = s.expanding(60).std()
            p = (-(s - mu) / sd).clip(-1, 1).fillna(0.0)
        elif mode == "longflat":
            p = (s < -thr).astype(float)
        else:
            raise ValueError(mode)
        if vol_target:
            vol = np.sqrt(f.rv.ewm(span=20, adjust=False).mean() * 250)  # intraday RV based, past-only
            p = p * (vol_target / vol).clip(upper=max_pos)
        p = p.clip(-max_pos, max_pos)
        return vnf.daily_to_bars(b, p.astype(float))
    return positions


positions = make_positions(**PARAMS)

if __name__ == "__main__":
    variants = {"rsk_sign": make_positions(signal="rsk"),
                "rsj_longflat": make_positions(signal="rsj", mode="longflat"),
                "rsj_ewm2": make_positions(signal="rsj", span=2),
                "rsj_z": make_positions(signal="rsj", mode="z")}
    out = vnf.run("S13", "Realized moments: contrarian on daily relative signed jump variation (5m)", positions,
                  meta={"family": "realized higher moments / semivariance", "year": 2015, "params": PARAMS,
                        "trial_count": 11}, variants=variants)
    print(vnf.summary_line(out))
