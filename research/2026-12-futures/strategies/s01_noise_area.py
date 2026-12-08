"""S01: Intraday momentum "noise area" (Zarattini, Aziz & Barbon 2024, SSRN 4824172) adapted to VN30F1M.

Noise area at bar-close time t of day d (moves measured in % of the raw 09:00 open):
    sigma_t = mean over the previous LOOKBACK sessions of |c_{d',t} / O_{d'} - 1|
    UB_t = max(O_d, C_{d-1}) * (1 + MULT * sigma_t)   LB_t = min(O_d, C_{d-1}) * (1 - MULT * sigma_t)
Decisions only at discrete checkpoints (every STEP minutes from 09:00 + STEP, morning and afternoon):
    c > max(UB, VWAP) -> long, c < min(LB, VWAP) -> short; a long is closed when c < max(UB, VWAP)
    (short: c > min(LB, VWAP)), i.e. the VWAP/boundary trailing stop of the paper.
Flat at FLAT_LABEL (filled next bar). Size = min(MAXPOS, TV / sigma_daily_14) contracts (vol targeting),
sigma_daily_14 = std of the previous 14 daily close-to-close returns (raw prices).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf


def make(lookback=14, mult=1.0, step=30, tv=0.012, maxpos=2.0, flat_label="14:25", use_vwap=True,
         stop_every_bar=False, sized=True):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        lab = b.index.strftime("%H:%M").values
        dates = b.date.values
        c, raw = b.c.values, b.raw_c.values
        adj = c - raw
        starts = np.r_[0, np.where(dates[1:] != dates[:-1])[0] + 1]
        ends = np.r_[starts[1:], len(b)]
        n_days = len(starts)
        # raw open of each session and raw close (ATC / last bar) of each session
        o_raw = b.o.values[starts] - adj[starts]
        last_close_raw = raw[ends - 1]
        has_atc = b.atc.values[ends - 1]
        # move matrix: day x label, % move from open at bar close
        mv = np.abs(raw / np.repeat(o_raw, ends - starts) - 1.0)
        labels = sorted(set(lab))
        li = {l: k for k, l in enumerate(labels)}
        lab_idx = np.array([li[l] for l in lab])
        day_idx = np.repeat(np.arange(n_days), ends - starts)
        M = np.full((n_days, len(labels)), np.nan)
        M[day_idx, lab_idx] = mv
        # sigma for day d = nanmean of previous lookback days (shifted), only complete sessions count
        Mc = M.copy()
        Mc[~has_atc] = np.nan
        sig = pd.DataFrame(Mc).shift(1).rolling(lookback, min_periods=lookback // 2).mean().values
        # daily vol from completed sessions
        cl = pd.Series(np.where(has_atc, last_close_raw, np.nan))
        r = cl / cl.shift(1) - 1
        dvol = r.shift(1).rolling(14, min_periods=10).std().values
        prev_close = cl.shift(1).values
        # VWAP (raw)
        tp = (b.h.values + b.l.values + c) / 3.0 - adj
        v = b.v.values.astype(float)
        # checkpoints: bar labels whose close is at a multiple of step minutes from 09:00 or 13:00
        mins = np.array([int(l[:2]) * 60 + int(l[3:]) for l in lab]) + 5
        rel = np.where(mins <= 11 * 60 + 30, mins - 9 * 60, mins - 13 * 60)
        check = (rel > 0) & (rel % step == 0) & ~b.atc.values
        pos = np.zeros(len(b))
        for d in range(n_days):
            s, e = starts[d], ends[d]
            if not np.isfinite(prev_close[d]) or not np.isfinite(dvol[d]) or dvol[d] <= 0:
                continue
            size = min(maxpos, tv / dvol[d]) if sized else 1.0
            O = o_raw[d]
            hi_ref, lo_ref = max(O, prev_close[d]), min(O, prev_close[d])
            cv = np.cumsum(v[s:e])
            cpv = np.cumsum(v[s:e] * tp[s:e])
            p = 0
            for i in range(s, e):
                if lab[i] >= flat_label or b.atc.values[i]:
                    p = 0
                    pos[i] = 0
                    continue
                sg = sig[d, lab_idx[i]]
                if not np.isfinite(sg):
                    pos[i] = p * size
                    continue
                ub, lb = hi_ref * (1 + mult * sg), lo_ref * (1 - mult * sg)
                vw = cpv[i - s] / cv[i - s] if cv[i - s] > 0 else raw[i]
                px = raw[i]
                if check[i] or (stop_every_bar and p != 0):
                    if p == 1 and px < (max(ub, vw) if use_vwap else ub):
                        p = 0
                    elif p == -1 and px > (min(lb, vw) if use_vwap else lb):
                        p = 0
                if check[i]:
                    if px > (max(ub, vw) if use_vwap else ub):
                        p = 1
                    elif px < (min(lb, vw) if use_vwap else lb):
                        p = -1
                pos[i] = p * size
        return pd.Series(pos, index=b.index)
    return positions


positions = make()

if __name__ == "__main__":
    out = vnf.run("S01", "Noise-area intraday momentum (Zarattini-Aziz-Barbon 2024)", positions,
                  meta={"family": "intraday momentum noise area", "year": 2024,
                        "params": {"lookback": 14, "mult": 1.0, "step": 30, "tv": 0.012, "maxpos": 2.0,
                                   "flat_label": "14:25 (exit at ATC)", "use_vwap": True},
                        "trials": 24, "params_from": "dev_eval on PRE; paper defaults kept (plateau)"},
                  variants={"step60": make(step=60), "step15": make(step=15),
                            "unsized_1lot": make(sized=False), "exit_1425_not_atc": make(flat_label="14:20")})
    print(vnf.summary_line(out))
