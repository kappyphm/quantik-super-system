"""S07: Meta-labeling + triple-barrier (Lopez de Prado 2018; Joubert 2022).

Primary signal (fixed a priori): 5-min Donchian breakout. Close breaks above the highest high
(below the lowest low) of the previous N bars, first bar of the break, 09:30-14:00, only when flat.
Exit by triple barrier on closes: TP = SL = M * sigma5 * sqrt(H) points, vertical barrier H bars,
hard flat from 14:20. sigma5 = std of 5-min close changes over the last 240 bars.
Secondary model: random forest on event features, labels = 1 if the primary trade earned more than
the round-trip cost. Walk-forward quarterly refit on an expanding window with purge (only events
whose exit is known before the refit session) and a 1-session embargo; models cached per refit date.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import math
import numpy as np, pandas as pd
from scipy.stats import norm
import vnf

CFG = dict(N=12, M=1.0, H=24, sig_win=240, cost=0.314, leaf=100, trees=300, min_train=1500,
           first_refit="2020-10-01", model="rf")
_CACHE = {}

FEATS = ["side", "tod", "volp", "width", "brk", "ret_open", "gap", "ret3", "vratio", "r1d", "r5d",
         "dvol", "basis", "nev", "dow", "rngpos"]


def _prep(data, cfg):
    b = data.bars
    n = len(b)
    lab = b.index.strftime("%H:%M").values
    o, h, l, c, v = (b[k].values.astype(float) for k in "ohlcv")
    dates = b.date.values
    N, H = cfg["N"], cfg["H"]
    dc = np.r_[np.nan, np.diff(c)]
    sig = pd.Series(dc).rolling(cfg["sig_win"], min_periods=cfg["sig_win"]).std().values
    hh = pd.Series(h).shift(1).rolling(N, min_periods=N).max().values
    ll = pd.Series(l).shift(1).rolling(N, min_periods=N).min().values
    up = c > hh
    dn = c < ll
    up_new = up & ~np.r_[False, up[:-1]]
    dn_new = dn & ~np.r_[False, dn[:-1]]
    tmask = (lab >= "09:30") & (lab <= "14:00") & ~b.atc.values & np.isfinite(sig) & (sig > 0)
    side = np.where(up_new & tmask, 1, np.where(dn_new & tmask, -1, 0))
    ev = np.where(side != 0)[0]

    # session-level info (previous completed sessions only)
    first = np.r_[True, dates[1:] != dates[:-1]]
    sess_id = np.cumsum(first) - 1
    starts = np.where(first)[0]
    ends = np.r_[starts[1:], n]
    s_open = o[starts]
    s_close = c[ends - 1]
    prev_close = np.r_[np.nan, s_close[:-1]]
    dret = np.diff(np.r_[np.nan, s_close])            # session close change
    dvol = pd.Series(dret).rolling(20, min_periods=10).std().values  # through session k
    # values known at session k from previous sessions
    p_dvol = np.r_[np.nan, dvol[:-1]]
    p_r1 = np.r_[np.nan, dret[:-1]]
    p_r5 = np.r_[np.nan, pd.Series(s_close).diff(5).values[:-1]]
    p_hi20 = np.r_[np.nan, pd.Series(b.h.groupby(sess_id).max().values).rolling(20, min_periods=10).max().values[:-1]]
    p_lo20 = np.r_[np.nan, pd.Series(b.l.groupby(sess_id).min().values).rolling(20, min_periods=10).min().values[:-1]]
    vmean = pd.Series(v).rolling(cfg["sig_win"], min_periods=50).mean().values
    v3 = pd.Series(v).rolling(3, min_periods=1).sum().values
    try:
        ix = data.idx5.c.reindex(b.index).values
    except Exception:
        ix = np.full(n, np.nan)
    raw = b.raw_c.values

    rows = []
    nev_day = {}
    for i in ev:
        s = side[i]
        k = sess_id[i]
        sg = sig[i]
        cnt = nev_day.get(k, 0)
        nev_day[k] = cnt + 1
        tmin = int(lab[i][:2]) * 60 + int(lab[i][3:])
        dv = p_dvol[k]
        lvl = hh[i] if s > 0 else ll[i]
        rngpos = (c[i] - p_lo20[k]) / (p_hi20[k] - p_lo20[k]) if np.isfinite(p_hi20[k]) and p_hi20[k] > p_lo20[k] else np.nan
        rows.append([s, tmin, sg / c[i], (hh[i] - ll[i]) / sg, s * (c[i] - lvl) / sg,
                     s * (c[i] - s_open[k]) / sg, s * (s_open[k] - prev_close[k]) / sg if np.isfinite(prev_close[k]) else np.nan,
                     s * (c[i] - c[max(0, i - 3)]) / sg, v3[i] / (3 * vmean[i]) if vmean[i] > 0 else np.nan,
                     s * p_r1[k] / dv if dv > 0 else np.nan, s * p_r5[k] / dv if dv > 0 else np.nan,
                     dv / c[i] if np.isfinite(dv) else np.nan,
                     s * (raw[i] - ix[i]) / sg if np.isfinite(ix[i]) else np.nan,
                     cnt, pd.Timestamp(dates[i]).dayofweek, s * (rngpos - 0.5) if np.isfinite(rngpos) else np.nan])
    X = pd.DataFrame(rows, columns=FEATS, index=ev)

    # triple-barrier labels on closes (exit = first bar where a barrier is met; inf if unknown)
    exit_i = np.full(len(ev), -1)
    ret = np.full(len(ev), np.nan)
    for j, i in enumerate(ev):
        s = side[i]
        w = cfg["M"] * sig[i] * math.sqrt(H)
        e = -1
        for t in range(i + 1, min(n, i + H + 1)):
            if dates[t] != dates[i]:
                break
            m = s * (c[t] - c[i])
            if m >= w or m <= -w or t - i >= H or lab[t] >= "14:20" or b.atc.values[t]:
                e = t
                break
        else:
            pass
        if e == -1:
            # session changed before any barrier (should not happen: 14:20 flat) or data ended
            if i + 1 < n and (dates[min(n - 1, i + H)] != dates[i] or i + H < n):
                # find last bar of this session before 14:20 boundary
                t = i + 1
                while t < n and dates[t] == dates[i] and not (lab[t] >= "14:20"):
                    t += 1
                if t < n:
                    e = t
        if e != -1:
            exit_i[j] = e
            ret[j] = s * (c[e] - c[i])
    return dict(b=b, n=n, lab=lab, c=c, sig=sig, side=side, ev=ev, X=X, exit_i=exit_i, ret=ret,
                dates=dates, sess_id=sess_id)


def _refit_dates(sessions, cfg):
    q = pd.date_range(cfg["first_refit"], sessions[-1] + pd.Timedelta(days=1), freq="QS")
    out = []
    for d in q:
        s = sessions[sessions >= d]
        if len(s):
            out.append(s[0])
    return sorted(set(out))


def _model(cfg):
    if cfg["model"] == "lgbm":
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=cfg["leaf"],
                                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, num_threads=1,
                                  random_state=0, verbose=-1)
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=cfg["trees"], min_samples_leaf=cfg["leaf"], max_features="sqrt",
                                  class_weight="balanced_subsample", n_jobs=1, random_state=0)


def _probs(P, cfg):
    """Meta probability for every primary event (nan where no model yet)."""
    ev, X, exit_i, ret, dates = P["ev"], P["X"], P["exit_i"], P["ret"], P["dates"]
    sessions = pd.DatetimeIndex(np.unique(dates))
    ev_date = pd.DatetimeIndex(dates[ev])
    prob = np.full(len(ev), np.nan)
    rds = _refit_dates(sessions, cfg)
    y_all = (ret > cfg["cost"]).astype(int)
    Xv = X.fillna(-999.0).values
    idx = P["b"].index
    for a, T in enumerate(rds):
        Tn = rds[a + 1] if a + 1 < len(rds) else None
        test = (ev_date >= T) if Tn is None else ((ev_date >= T) & (ev_date < Tn))
        if not test.any():
            continue
        prev_s = sessions[sessions < T]
        if len(prev_s) < 2:
            continue
        emb = prev_s[-1]                             # 1-session embargo
        t0 = idx[idx >= T][0]
        known = (exit_i >= 0) & (ev_date < emb)
        known &= np.array([idx[e] < t0 if e >= 0 else False for e in exit_i])  # purge
        if known.sum() < cfg["min_train"]:
            continue
        key = (str(T), cfg["N"], cfg["M"], cfg["H"], cfg["sig_win"], cfg["cost"], cfg["leaf"], cfg["trees"], cfg["model"])
        if key not in _CACHE:
            mdl = _model(cfg)
            mdl.fit(Xv[known], y_all[known])
            _CACHE[key] = mdl
        prob[test] = _CACHE[key].predict_proba(Xv[test])[:, 1]
    return prob


def _size(p, mode):
    if not np.isfinite(p):
        return 0.0
    if mode == "primary":
        return 1.0
    if p <= 0.5:
        return 0.0
    if mode == "filter":
        return 1.0
    z = (p - 0.5) / math.sqrt(p * (1 - p))
    return float(np.clip(np.round(2.0 * (2 * norm.cdf(z) - 1) / 0.1) * 0.1, 0.0, 2.0)) if mode == "ldp" else 1.0


def _simulate(P, prob, cfg, mode):
    n, lab, c, sig, side, dates = P["n"], P["lab"], P["c"], P["sig"], P["side"], P["dates"]
    atc = P["b"].atc.values
    pmap = dict(zip(P["ev"], prob))
    pos = np.zeros(n)
    cur, ent, w, t_in, sd = 0.0, 0.0, 0.0, 0, 0
    H = cfg["H"]
    for i in range(n):
        if lab[i] >= "14:20" or atc[i]:
            cur = 0.0
            pos[i] = 0.0
            continue
        if cur != 0:
            m = sd * (c[i] - ent)
            if m >= w or m <= -w or i - t_in >= H or dates[i] != dates[t_in]:
                cur = 0.0
        elif side[i] != 0:
            p = pmap.get(i, np.nan)
            if mode == "primary_all":
                sz = 1.0
            else:
                sz = _size(p, mode)
            if sz > 0:
                sd = side[i]
                cur = sd * sz
                ent, t_in = c[i], i
                w = cfg["M"] * sig[i] * math.sqrt(H)
        pos[i] = cur
    return pos


def make(mode="ldp", **over):
    cfg = dict(CFG, **over)

    def positions(data):
        P = _prep(data, cfg)
        prob = _probs(P, cfg) if mode != "primary_all" else np.full(len(P["ev"]), np.nan)
        return pd.Series(_simulate(P, prob, cfg, mode), index=P["b"].index)
    return positions


positions = make("ldp")

if __name__ == "__main__":
    variants = {
        "primary_only_1lot_all": make("primary_all"),
        "primary_only_1lot_when_model": make("primary"),
        "meta_filter_1lot": make("filter"),
        "meta_lgbm_ldp": make("ldp", model="lgbm"),
    }
    out = vnf.run("S07", "Meta-labeling RF on 5m Donchian breakout, triple barrier, LdP sizing", positions,
                  meta={"family": "meta-labeling + triple barrier", "year": 2018, "cfg": CFG,
                        "params_from": "dev_eval on PRE, see S07_research.md"},
                  variants=variants, n_cuts=6)
    print(vnf.summary_line(out))
    print(out["variants"])
