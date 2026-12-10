"""S18: calendar / expiration effects on VN30F1M (day-of-week, turn-of-month, pre-Tet, expiry Thursday).

All rules depend only on the calendar, which is known in advance:
  * weekday, 3rd-Thursday expiry (exchange rule),
  * Lunar New Year dates (astronomical, fixed long before; hard-coded table) -> pre-Tet session is the
    last weekday on or before LNY-3 (rule checked on PRE only),
  * fixed-by-law solar holidays (01-01, 04-30, 05-01, 09-02) used only to decide the last session of a month.
No price data is used for signals; data.bars only provides the bar grid.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

LNY = pd.DatetimeIndex(["2019-02-05", "2020-01-25", "2021-02-12", "2022-02-01", "2023-01-22", "2024-02-10",
                        "2025-01-29", "2026-02-17", "2027-02-06"])
FIXED_HOL = [(1, 1), (4, 30), (5, 1), (9, 2)]


def _is_hol(d):
    if (d.month, d.day) in FIXED_HOL:
        return True
    return any(-3 <= (d - t).days <= 4 for t in LNY)   # approximate Tet closure window


def _next_bday(d):
    x = d + pd.Timedelta(days=1)
    while x.dayofweek >= 5 or _is_hol(x):
        x += pd.Timedelta(days=1)
    return x


def _pre_tet(d):
    for t in LNY:
        x = t - pd.Timedelta(days=3)
        while x.dayofweek >= 5:
            x -= pd.Timedelta(days=1)
        if d == x:
            return True
    return False


def _seq_next(d, lab):
    """Next bar (date, label) of the exchange grid after bar (d, lab), from the calendar only."""
    if lab == "14:45":
        return _next_bday(d), "09:00"
    if lab == "14:25":
        return d, "14:45"
    if lab == "11:25":
        return d, "13:00"
    t = pd.Timestamp("2000-01-01 " + lab) + pd.Timedelta(minutes=5)
    return d, t.strftime("%H:%M")


def make(mon_short=True, wed_long=True, wed_mode="cc", tom=False, pre_tet=False, expiry_pm=False, size=1.0):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        lab = b.index.strftime("%H:%M").values
        dates = pd.DatetimeIndex(b.date.values)
        sess = pd.DatetimeIndex(pd.unique(b.date.values))
        kst = pd.Series(1, index=sess).groupby(sess.to_period("M")).cumsum()

        def k_of(d):
            if d in kst.index:
                return int(kst[d])
            prev = sess[sess < d]
            if len(prev) and prev[-1].to_period("M") == d.to_period("M"):
                return int(kst[prev[-1]]) + 1
            return 1

        def in_tom(d):
            return _next_bday(d).month != d.month or k_of(d) <= 3

        cache = {}

        def q_rule(d, l):
            key = (d, l)
            if key in cache:
                return cache[key]
            atc = l == "14:45"
            nd = _next_bday(d)
            q = 0.0
            if mon_short and not atc and d.dayofweek == 0:
                q -= 1
            if wed_long:
                if not atc and d.dayofweek == 2:
                    q += 1
                if atc and wed_mode == "cc" and nd.dayofweek == 2:
                    q += 1
            if tom:
                if (not atc and in_tom(d)) or (atc and in_tom(nd)):
                    q += 1
            if pre_tet:
                if (not atc and _pre_tet(d)) or (atc and _pre_tet(nd)):
                    q += 1
            if expiry_pm and d == vnf._third_thursday(d.year, d.month) and "13:00" <= l <= "14:25":
                q += 1
            cache[key] = q
            return q

        tgt = np.array([q_rule(*_seq_next(d, l)) for d, l in zip(dates, lab)])
        return pd.Series(np.clip(tgt * size, -2, 2), index=b.index)
    return positions


# final configuration (chosen on PRE via dev_eval): long VN30F1M from Tuesday ATC to Wednesday ATC
positions = make(mon_short=False, wed_long=True, wed_mode="cc")

VARIANTS = {
    "WED_ID": make(mon_short=False, wed_long=True, wed_mode="id"),
    "MON_SHORT+WED_CC": make(mon_short=True, wed_long=True, wed_mode="cc"),
    "TOM": make(mon_short=False, wed_long=False, tom=True),
    "ALL5": make(mon_short=True, wed_long=True, wed_mode="cc", tom=True, pre_tet=True, expiry_pm=True),
}

if __name__ == "__main__":
    out = vnf.run("S18", "Calendar: long Tue ATC -> Wed ATC (day-of-week)", positions, variants=VARIANTS,
                  meta={"family": "calendar / expiration effects", "year": "1987-2008",
                        "trial_count": 158, "trial_note": "~150 conditional-mean comparisons in exploration + 8 dev_eval configs",
                        "params_from": "dev_eval on PRE"})
    print(vnf.summary_line(out))
