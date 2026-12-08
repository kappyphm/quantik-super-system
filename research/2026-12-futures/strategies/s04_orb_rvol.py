"""S04: Opening Range Breakout, 2023-2024 generation (Zarattini & Aziz 2023; Zarattini, Barbon & Aziz 2024)
adapted to VN30F1M.

Rules (per session, at most one trade):
  * Opening range (OR) = first RANGE_MIN minutes from 09:00 (5-min bars).
  * Relative volume RVOL = OR volume today / mean OR volume of the previous RVOL_N sessions.
    Trade only if RVOL >= RVOL_MIN (the "in play" filter).
  * Entry: first bar close above OR high (long) or below OR low (short), up to LAST_ENTRY.
  * Stop: entry close -/+ ATR_K * ATR(14) of completed daily VN30F1M sessions (stop checked on the
    bar's high/low, exit at next open). Optional profit target at TARGET_R multiples of the stop distance.
  * Exit at end of session (target 0 from 14:20, filled 14:25).
  * Size 1 contract.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf


def make(range_min=15, rvol_min=0.0, rvol_n=14, atr_k=None, target_r=None, last_entry="14:15",
         stop_mode="atr", atr_n=14):
    """stop_mode: 'atr' (ATR_K * ATR stop), 'opp' (opposite side of OR, like S00), 'atr_or_opp' (tighter)."""
    nbar = range_min // 5

    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        lab = b.index.strftime("%H:%M").values
        o, h, l, c, v = b.o.values, b.h.values, b.l.values, b.c.values, b.v.values.astype(float)
        atc, dates = b.atc.values, b.date.values
        # ATR from completed daily sessions (data.daily drops a partial last session)
        d = data.daily
        tr = pd.concat([d.h - d.l, (d.h - d.c.shift()).abs(), (d.l - d.c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(atr_n).mean()
        sessions = pd.DatetimeIndex(pd.unique(dates))
        # ATR known before session D opens = ATR through the previous session (works when D is partial)
        atr_prev = atr.reindex(sessions).shift(1)
        pos = np.zeros(len(b))
        starts = np.r_[0, np.where(dates[1:] != dates[:-1])[0] + 1, len(b)]
        or_vol_hist = []
        for s, e in zip(starts[:-1], starts[1:]):
            rng = np.where(lab[s:e] < f"09:{range_min:02d}")[0] if range_min < 60 else None
            if len(rng) < nbar or not np.all(rng[:nbar] == np.arange(nbar)):
                continue
            hi, lo = h[s:s + nbar].max(), l[s:s + nbar].min()
            orv = v[s:s + nbar].sum()
            hist = or_vol_hist[-rvol_n:]
            or_vol_hist.append(orv)
            if rvol_min > 0:
                if len(hist) < rvol_n or np.mean(hist) <= 0 or orv / np.mean(hist) < rvol_min:
                    continue
            day = pd.Timestamp(dates[s])
            a = atr_prev.get(day, np.nan)
            if stop_mode != "opp" and not np.isfinite(a):
                continue
            p, done, stop, tgt = 0, False, np.nan, np.nan
            for i in range(s + nbar, e):
                if lab[i] >= "14:20" or atc[i]:
                    pos[i] = 0
                    continue
                if p == 0:
                    if not done and lab[i] <= last_entry:
                        if c[i] > hi:
                            p = 1
                        elif c[i] < lo:
                            p = -1
                        if p != 0:
                            done = True
                            if stop_mode == "opp":
                                stop = lo if p == 1 else hi
                            elif stop_mode == "atr":
                                stop = c[i] - p * atr_k * a
                            else:  # tighter of the two
                                sa = c[i] - p * atr_k * a
                                so = lo if p == 1 else hi
                                stop = max(sa, so) if p == 1 else min(sa, so)
                            dist = abs(c[i] - stop)
                            tgt = c[i] + p * target_r * dist if target_r else np.nan
                else:
                    if stop_mode == "opp":
                        hit = (p == 1 and c[i] < stop) or (p == -1 and c[i] > stop)
                    else:
                        hit = (p == 1 and l[i] <= stop) or (p == -1 and h[i] >= stop)
                    if np.isfinite(tgt):
                        hit = hit or (p == 1 and h[i] >= tgt) or (p == -1 and l[i] <= tgt)
                    if hit:
                        p = 0
                pos[i] = p
        return pd.Series(pos, index=b.index)

    return positions


# Final configuration (chosen on PRE only via dev_eval; see results/S04_research.md)
CONFIG = dict(range_min=15, rvol_min=0.0, atr_k=0.2, target_r=5, stop_mode="atr")
VARIANTS = {
    "S00_replica_orb15_opp": dict(range_min=15, stop_mode="opp"),
    "paper_orb5_atr0.1": dict(range_min=5, stop_mode="atr", atr_k=0.1),
    "orb15_atr0.2_rvol1.0": dict(range_min=15, stop_mode="atr", atr_k=0.2, rvol_min=1.0),
    "orb15_tighter_atr0.2_or_opp": dict(range_min=15, stop_mode="atr_or_opp", atr_k=0.2),
}
positions = make(**CONFIG)

if __name__ == "__main__":
    out = vnf.run("S04", "ORB 2023-24 (range/RVOL/ATR stop) final", positions,
                  meta={"family": "opening range breakout (Zarattini-Aziz 2023, Zarattini-Barbon-Aziz 2024)",
                        "year": 2023, "config": CONFIG, "variants": VARIANTS, "trial_count": 24},
                  variants={k: make(**v) for k, v in VARIANTS.items()})
    print(vnf.summary_line(out))
