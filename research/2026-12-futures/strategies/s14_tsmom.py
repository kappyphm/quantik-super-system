"""S14: Time-series momentum (Moskowitz-Ooi-Pedersen 2012) on VN30F1M, daily decision at ATC.

position_d = clip( mean_L sign(R_{d,L}) * TV / sigma_d , -2, 2 )   [contracts]
  R_{d,L}  : futures excess return over the last L sessions (back-adjusted points, sign only)
  sigma_d  : ex-ante annualised vol, EWMA of squared daily futures returns (com=60, as in MOP 2012)
  TV       : target vol (1 contract when sigma == TV)
Decided at the ATC of day d with data through d, filled at the open of d+1 (vnf.daily_to_bars).
Optional rebalance every `step` sessions (session counter anchored at the first futures session).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

CFG = dict(lookbacks=(189,), tv=0.20, scaled=True, step=5, com=60, long_only=False)


def daily_target(data: vnf.Data, lookbacks=(126,), tv=0.20, scaled=True, step=1, com=60, long_only=False):
    d = data.daily
    c, raw = d.c, d.raw_c
    r = c.diff() / raw.shift(1)
    sig = sum(np.sign(c - c.shift(L)) for L in lookbacks) / len(lookbacks)
    sig = sig.where(pd.concat([c.shift(L) for L in lookbacks], axis=1).notna().all(axis=1))
    if long_only == "bh":      # benchmark: always long, same vol targeting
        sig = sig * 0 + 1.0
    elif long_only:
        sig = sig.clip(lower=0)
    vol = np.sqrt((r ** 2).ewm(com=com, min_periods=60).mean()) * np.sqrt(250)
    w = sig * (tv / vol) if scaled else sig
    w = w.clip(-2, 2).fillna(0.0)
    if step > 1:
        k = np.arange(len(w))
        w = w.where(k % step == 0).ffill().fillna(0.0)
    return w


def make(**kw):
    cfg = {**CFG, **kw}
    def fn(data: vnf.Data) -> pd.Series:
        return vnf.daily_to_bars(data.bars, daily_target(data, **cfg))
    return fn


positions = make()

if __name__ == "__main__":
    out = vnf.run("S14", "TSMOM sign(189d) x vol-target 20%, weekly rebalance at ATC", positions,
                  meta={"family": "time-series momentum (MOP 2012)", "year": 2012,
                        "cfg": {k: str(v) for k, v in CFG.items()},
                        "trial_count_futures_PRE": 15, "trial_count_vnindex_long_2000_2026_05": 20},
                  variants={"blend_21_63_252_w": make(lookbacks=(21, 63, 252)),
                            "L126_w": make(lookbacks=(126,)),
                            "L189_unscaled_w": make(scaled=False),
                            "BH_voltarget_w": make(long_only="bh")})
    print(vnf.summary_line(out))
