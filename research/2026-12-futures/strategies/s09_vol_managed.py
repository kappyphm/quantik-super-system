"""S09: Volatility-managed long VN30F1M (Moreira & Muir 2017; Harvey et al. 2018).

Daily decision at the ATC of day d (via vnf.daily_to_bars), held through day d+1:
    RV_d     = sum of squared 5-min log returns of session d + squared overnight log return
    sighat_d = forecast of next-day vol from RV (EWMA, rolling mean or HAR-RV, walk-forward)
    w_d      = clip((sbar_d / sighat_d) ** p, 0, WMAX)        p = 2: 1/variance (MM), p = 1: 1/vol
    sbar_d   = expanding median of sighat over all PRIOR days (real-time scaling, no full-sample c)
Optional trend filter: w_d = 0 when close_d < SMA_N(close) (back-adjusted series).
Rebalance band: the held weight changes only when |w_new - w_held| > BAND (cuts fractional churn).
Before MIN_HIST days of history, w = 1 (plain buy-and-hold).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

CFG = dict(model="ewma", hl=10, L=22, p=2, wmax=2.0, band=0.25, trend=0, min_hist=250, scale="median")


def daily_rv(bars: pd.DataFrame) -> pd.DataFrame:
    lc = np.log(bars.c.values)
    lo = np.log(bars.o.values)
    date = bars.date.values
    first = np.r_[True, date[1:] != date[:-1]]
    prev_c = np.r_[lc[0], lc[:-1]]
    r = lc - prev_c
    # first bar of a session: split into overnight gap (prev close -> open) and intrabar (open -> close)
    r_on = np.where(first, lo - prev_c, 0.0)
    r_in = np.where(first, lc - lo, r)
    r_on[0] = 0.0
    df = pd.DataFrame({"date": date, "in2": r_in ** 2, "on2": r_on ** 2, "c": bars.c.values})
    g = df.groupby("date")
    out = pd.DataFrame({"rv": g.in2.sum() + g.on2.sum(), "c": g.c.last()})
    # keep only completed sessions (ATC bar present)
    done = bars.groupby("date").atc.any()
    return out[done.reindex(out.index).values]


def forecast_var(rv: pd.Series, cfg) -> pd.Series:
    m = cfg["model"]
    if m == "ewma":
        return rv.ewm(halflife=cfg["hl"], adjust=False).mean()
    if m == "roll":
        return rv.rolling(cfg["L"], min_periods=5).mean()
    if m == "har":
        # HAR-RV on log RV, refit at each month start on an expanding window of prior data only
        x = np.log(rv.clip(lower=1e-10))
        d1, d5, d22 = x, x.rolling(5).mean(), x.rolling(22).mean()
        X = pd.concat([d1, d5, d22], axis=1).values
        y = x.shift(-1).values
        n = len(x)
        pred = np.full(n, np.nan)
        months = rv.index.to_period("M")
        starts = np.r_[0, np.where(months[1:] != months[:-1])[0] + 1, n]
        for s, e in zip(starts[:-1], starts[1:]):
            # training rows j < s-1 so that target y_j = x_{j+1} is known before day s
            tr = np.arange(22, max(22, s - 1))
            tr = tr[np.isfinite(X[tr]).all(1) & np.isfinite(y[tr])]
            if len(tr) < 200:
                continue
            A = np.c_[np.ones(len(tr)), X[tr]]
            beta, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
            resid = y[tr] - A @ beta
            s2 = resid.var()
            blk = np.arange(s, e)
            pred[blk] = np.exp(np.c_[np.ones(len(blk)), X[blk]] @ beta + 0.5 * s2)
        return pd.Series(pred, index=rv.index)
    raise ValueError(m)


def daily_weights(data: vnf.Data, cfg=None) -> pd.Series:
    cfg = {**CFG, **(cfg or {})}
    d = daily_rv(data.bars)
    vhat = forecast_var(d.rv, cfg)
    sig = np.sqrt(vhat)
    if cfg["scale"] == "median":
        sbar = sig.expanding(min_periods=cfg["min_hist"]).median().shift(1)
    else:
        sbar = sig.expanding(min_periods=cfg["min_hist"]).mean().shift(1)
    raw = (sbar / sig) ** cfg["p"]
    raw = raw.clip(0, cfg["wmax"])
    raw[sbar.isna() | sig.isna()] = 1.0
    if cfg.get("const"):
        raw[:] = 1.0
    if cfg["trend"]:
        sma = d.c.rolling(cfg["trend"]).mean()
        raw[(d.c < sma).values & sma.notna().values] = 0.0
    w = raw.values.copy()
    held = np.empty_like(w)
    h = 1.0
    for i, x in enumerate(w):
        if abs(x - h) > cfg["band"] or (x == 0.0 and h != 0.0):
            h = x
        held[i] = h
    return pd.Series(held, index=d.index)


def make(cfg=None):
    def fn(data: vnf.Data) -> pd.Series:
        return vnf.daily_to_bars(data.bars, daily_weights(data, cfg))
    return fn


positions = make()

if __name__ == "__main__":
    FINAL = dict(model="har", p=1)
    VARIANTS = {"benchmark_buyhold_1": dict(const=True),
                "har_p2_inverse_variance": dict(model="har", p=2),
                "har_p1_trend200": dict(model="har", p=1, trend=200),
                "buyhold_trend200": dict(const=True, trend=200)}
    META = {"family": "volatility-managed exposure", "year": 2017,
            "refs": "Moreira-Muir 2017 JF; Cederburg et al. 2020 JFE; Barroso-Detzel 2021 JFE; Harvey et al. 2018 JPM",
            "final_cfg": {**CFG, **FINAL}, "trial_count": 24, "params_from": "vnf.dev_eval on PRE only"}
    out = vnf.run("S09", "Vol-managed long VN30F1M (HAR-RV, 1/vol, [0,2])", make(FINAL),
                  meta=META, variants={k: make(v) for k, v in VARIANTS.items()})
    print(vnf.summary_line(out))
