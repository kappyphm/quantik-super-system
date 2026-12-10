"""S06: Overnight drift on VN30F1M, conditioned on the same-day move (tug-of-war / overnight drift family).

Rule: at the close of the 14:25 bar compute z = (close_14:25 - previous ATC) / std of that quantity over
the previous LOOKBACK sessions. If z > Z_MIN go long SIZE contracts, filled at the ATC price (open of the
14:45 bar), hold overnight, exit at the open of the bar after EXIT_LABEL next session. Otherwise flat.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

Z_MIN = -0.5        # skip the overnight hold after a negative day (chosen on PRE, 11 trials)
LOOKBACK = 60
EXIT_LABEL = "09:00"  # target 0 decided at close of this bar -> exit at open of next bar (09:05)
SIZE = 1.0
SIGNAL_LABEL = "14:25"


def make(z_min=Z_MIN, lookback=LOOKBACK, exit_label=EXIT_LABEL, size=SIZE, short_below=None):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        lab = b.index.strftime("%H:%M")
        dates = b.date.values
        atc_px = b[b.atc].groupby("date").c.last()
        sig = b[lab == SIGNAL_LABEL]
        s = pd.Series(sig.c.values, index=sig.date.values)
        s = s[~s.index.duplicated(keep="last")]
        patc = atc_px.shift(1).reindex(s.index)           # previous session's ATC
        # previous ATC must be the session right before: use atc series aligned on session order
        sess = pd.Index(sorted(set(dates)))
        prev_atc = atc_px.reindex(sess).shift(1).reindex(s.index)
        r = s - prev_atc
        sd = r.shift(1).rolling(lookback, min_periods=lookback // 2).std()
        z = r / sd
        hold = pd.Series(0.0, index=s.index)
        hold[z > z_min] = size
        if short_below is not None:
            hold[z < short_below] = -size
        # map: target on 14:25 bar = hold(d); keep through ATC bar; next session hold until exit_label bar (inclusive)
        sess_hold = hold.reindex(sess).fillna(0.0)
        prev_hold = sess_hold.shift(1).fillna(0.0)
        tgt = np.zeros(len(b))
        bar_hold = sess_hold.reindex(dates).values
        bar_prev = prev_hold.reindex(dates).values
        is_sig = (lab == SIGNAL_LABEL)
        am = (lab < exit_label) & ~b.atc.values
        tgt[am] = bar_prev[am]
        tgt[is_sig | b.atc.values] = bar_hold[is_sig | b.atc.values]
        # a session without a 14:25 bar: no new hold (bar_hold is 0 there)
        return pd.Series(tgt, index=b.index)
    return positions


positions = make()

if __name__ == "__main__":
    variants = {
        "unconditional": make(z_min=-1e9),
        "exit_1000": make(exit_label="10:00"),
        "z_min_-1": make(z_min=-1.0),
        "long_short_z-1": make(short_below=-1.0),
    }
    out = vnf.run("S06", "Overnight drift ATC->09:05, skip if z<-0.5", positions,
                  meta={"family": "overnight drift / tug of war", "year": 2023,
                        "params": {"z_min": Z_MIN, "lookback": LOOKBACK, "exit_label": EXIT_LABEL, "size": SIZE},
                        "trial_count": 11}, variants=variants)
    print(vnf.summary_line(out))
