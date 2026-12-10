"""S08: Basis / carry timing on VN30F1M (Koijen-Moskowitz-Pedersen-Vrugt 2018 'Carry';
Hazelkorn-Moskowitz-Vasudevan 2023 'Beyond Basis Basics': bases negatively predict futures returns).

Daily signal at the 14:45 ATC print:
  basis_t = raw price of the contract held tomorrow - VN30 close   (both ATC prints, raw prices)
            (on expiry Thursday the contract held tomorrow is F2M, so F2M - VN30 is used)
  b_t     = 100 * basis_t / VN30_t                                 (percent of spot)
  z_t     = (b_t - rolling mean_W) / rolling std_W, clipped to [-3, 3], then mean of last SMOOTH z
Position for the next session = clip(-K * z_t, -MAXPOS, MAXPOS) (deep discount -> long, rich premium
-> short), optionally with a dead band |z| < BAND -> 0. Held overnight; filled at next open by harness.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

W, K, BAND, MAXPOS, SMOOTH = 250, 1.0, 0.0, 2.0, 5


def _expiry_flags(sessions):
    return np.array([t == vnf._third_thursday(t.year, t.month) for t in sessions])


def features(data: vnf.Data) -> pd.DataFrame:
    dl = data.daily
    idx = data.idx_d
    f2 = data.f2
    f2 = f2[f2.index.strftime("%H:%M") <= vnf.ATC_LABEL]
    f2c = f2.c.groupby(f2.index.normalize()).last()
    df = pd.DataFrame({"f1": dl.raw_c}).join(idx.c.rename("s"), how="inner").join(f2c.rename("f2"))
    exp = _expiry_flags(df.index)
    held = np.where(exp & df.f2.notna().values, df.f2.values, df.f1.values)
    df["b"] = 100 * (held - df.s.values) / df.s.values
    return df


def make(w=W, k=K, band=BAND, maxpos=MAXPOS, smooth=SMOOTH):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        df = features(data)
        x = df.b
        mu = x.rolling(w, min_periods=w).mean()
        sd = x.rolling(w, min_periods=w).std()
        z = ((x - mu) / sd).clip(-3, 3)
        if smooth > 1:
            z = z.rolling(smooth, min_periods=1).mean()
        p = (-k * z).clip(-maxpos, maxpos)
        p[z.abs() < band] = 0.0
        p = p.fillna(0.0)
        return vnf.daily_to_bars(b, p)
    return positions


positions = make()


if __name__ == "__main__":
    variants = {"W120_S5": make(w=120, smooth=5), "W250_raw": make(w=250, smooth=1),
                "W120_raw": make(w=120, smooth=1)}
    out = vnf.run("S08", "Basis z-score carry timing (daily, ATC)", positions, variants=variants,
                  meta={"family": "carry / futures-spot basis", "year": 2018,
                        "params": {"W": W, "K": K, "BAND": BAND, "MAXPOS": MAXPOS, "SMOOTH": SMOOTH}, "trials": 11, "params_from": "dev_eval PRE grid"})
    print(vnf.summary_line(out))
