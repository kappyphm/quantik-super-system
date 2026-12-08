"""S19: Dual Thrust intraday volatility breakout (Michael Chalek), adapted to VN30F1M 5-min bars.

Range_N = max(HH - LC, HC - LL) over the last N completed sessions (adjusted daily VN30F1M).
Upper = Open_today + k1 * Range, Lower = Open_today - k2 * Range (Open = open of the 09:00 bar).
At each 5-min close: close > Upper -> long 1; close < Lower -> short 1; stays in the last signal
(reversal when the opposite band is crossed). No new signal after 14:15; flat from 14:20 (filled
14:25), never held overnight.
Variants: Larry Williams (N=1, range = prior H-L), R-Breaker (classic coefficients).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

N, K1, K2 = 1, 0.3, 0.4          # centre of the PRE plateau (229 configs tried, see results/S19_research.md)
LAST_ENTRY = "14:15"


def _day_open(b):
    return b.groupby("date").o.transform("first")


def dual_thrust(n=N, k1=K1, k2=K2, kind="dt"):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        d = data.daily
        if kind == "lw":      # Larry Williams: prior-day high-low range
            rng = (d.h - d.l).rolling(n).mean()
        else:
            hh, ll = d.h.rolling(n).max(), d.l.rolling(n).min()
            hc, lc = d.c.rolling(n).max(), d.c.rolling(n).min()
            rng = np.maximum(hh - lc, hc - ll)
        # range of the last completed session strictly before each session (no same-day info)
        sess = pd.DatetimeIndex(sorted(b.date.unique()))
        j = d.index.searchsorted(sess) - 1
        rv = rng.values
        r = pd.Series(np.where(j >= 0, rv[np.maximum(j, 0)], np.nan), index=sess)
        R = r.reindex(b.date).values
        op = _day_open(b).values
        up, dn = op + k1 * R, op - k2 * R
        c = b.c.values
        lab = b.index.strftime("%H:%M").values
        sig = np.where(c > up, 1.0, np.where(c < dn, -1.0, np.nan))
        sig[(lab > LAST_ENTRY) | b.atc.values | ~np.isfinite(R)] = np.nan
        s = pd.Series(sig, index=b.index).groupby(b.date.values).ffill().fillna(0.0)
        return vnf.intraday_flat(b, s, "14:20")
    return positions


def r_breaker(f1=0.35, f2=0.07, f3=0.25):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        d = data.daily
        H, L, C = d.h, d.l, d.c
        ssetup = H + f1 * (C - L)
        senter = (1 + f2) / 2 * (H + C) - f2 * L
        benter = (1 + f2) / 2 * (L + C) - f2 * H
        bsetup = L - f1 * (H - C)
        bbreak = ssetup + f3 * (ssetup - bsetup)
        sbreak = bsetup - f3 * (ssetup - bsetup)
        lv = pd.DataFrame({"ss": ssetup, "se": senter, "be": benter, "bs": bsetup, "bb": bbreak, "sb": sbreak})
        sess = pd.DatetimeIndex(sorted(b.date.unique()))
        prev = {}
        for s in sess:
            j = d.index.searchsorted(s) - 1    # last completed session strictly before s
            if j >= 0:
                prev[s] = lv.iloc[j].values
        lab = b.index.strftime("%H:%M").values
        h, l, c, atc, dates = b.h.values, b.l.values, b.c.values, b.atc.values, b.date.values
        pos = np.zeros(len(b))
        starts = np.r_[0, np.where(dates[1:] != dates[:-1])[0] + 1, len(b)]
        for st_, en in zip(starts[:-1], starts[1:]):
            s = pd.Timestamp(dates[st_])
            if s not in prev:
                continue
            ss, se, be, bs, bb, sb = prev[s]
            p, hi, lo = 0, -np.inf, np.inf
            for i in range(st_, en):
                hi, lo = max(hi, h[i]), min(lo, l[i])
                if lab[i] >= "14:20" or atc[i]:
                    pos[i] = 0
                    continue
                if lab[i] <= LAST_ENTRY:
                    if p == 0:
                        p = 1 if c[i] > bb else (-1 if c[i] < sb else 0)
                    elif p == 1 and hi > ss and c[i] < se:
                        p = -1
                    elif p == -1 and lo < bs and c[i] > be:
                        p = 1
                pos[i] = p
        return pd.Series(pos, index=b.index)
    return positions


positions = dual_thrust()

if __name__ == "__main__":
    variants = {
        "LarryWilliams_N1_k0.3": dual_thrust(1, 0.3, 0.3, "lw"),
        "RBreaker_classic": r_breaker(),
        "DualThrust_textbook_N4_k0.5": dual_thrust(4, 0.5, 0.5),
        "DualThrust_gridpeak_N3_k0.2": dual_thrust(3, 0.2, 0.2),
    }
    out = vnf.run("S19", f"Dual Thrust N={N} k1={K1} k2={K2}", positions, variants=variants,
                  meta={"family": "intraday volatility breakout (Dual Thrust / R-Breaker / L. Williams)",
                        "year": 1990, "params_from": "PRE grid 6x6x6 DT + 12 LW + 1 RB = 229 trials; plateau centre",
                        "trial_count": 229})
    print(vnf.summary_line(out))
