"""S03: intraday return forecast with LightGBM on OHLCV / microstructure-proxy features (VN30F1M).

Walk-forward: expanding window, refit at the first session of every quarter (from 2020-01) on all
sessions strictly before the refit session minus an embargo of EMBARGO sessions. Labels are
forward returns that end inside the same session (purge is automatic: no label crosses a session).
Signal z = prediction / std(in-sample predictions of the last 250 training sessions). Entry when
|z| > K, hold H bars (a new same-side or opposite signal extends / flips), flat from 14:20 bar.
LightGBM: num_threads=1, deterministic=True, fixed seed. Models are cached per refit by a hash of
the training matrix, so truncated replays (look-ahead check) reuse identical fits.
"""
import sys, os, hashlib, pickle
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

CACHE_DIR = os.environ.get("S03_CACHE", "/tmp/claude-0/s/056851791734/scratchpad/s03_cache")
FIRST_REFIT = "2020-01-01"
EMBARGO = 1
SEED = 42

CFG = dict(H=6, K=1.0, lr=0.02, n_est=500, leaves=7, min_child=800, label="fwd")
TRIALS = 10  # configurations evaluated with vnf.dev_eval on PRE
_MEM = {}


# ----------------------------------------------------------------------------- features
def features(data: vnf.Data):
    b = data.bars
    lab = b.index.strftime("%H:%M")
    date = b.date.values
    c, o, h, l, v = b.c.values, b.o.values, b.h.values, b.l.values, b.v.values.astype(float)
    n = len(b)
    first = np.r_[True, date[1:] != date[:-1]]
    sess_id = np.cumsum(first) - 1
    starts = np.where(first)[0]
    atc = b.atc.values
    lc = np.log(c)
    F = {}
    # returns over k bars, within session (NaN when crossing session start)
    pos_in_day = np.arange(n) - starts[sess_id]
    for k in (1, 3, 6, 12):
        r = lc - np.r_[np.full(k, np.nan), lc[:-k]]
        r[pos_in_day < k] = np.nan
        F[f"r{k}"] = r * 1e4
    day_open = o[starts][sess_id]
    F["r_day"] = (np.log(c) - np.log(day_open)) * 1e4
    # overnight gap: today's open vs previous session's last close (ATC)
    last_close = c[np.r_[starts[1:] - 1, n - 1]]
    prev_close = np.r_[np.nan, last_close[:-1]][sess_id]
    F["gap"] = (np.log(day_open) - np.log(prev_close)) * 1e4
    # realized vol of 5m returns, last 12 bars (in-session)
    r1 = pd.Series(F["r1"])
    F["rv12"] = r1.rolling(12, min_periods=4).std().values
    # running range position and VWAP distance
    s = pd.Series
    g = s(sess_id)
    hi = s(h).groupby(g).cummax().values
    lo = s(l).groupby(g).cummin().values
    F["rng_pos"] = np.where(hi > lo, (c - lo) / np.maximum(hi - lo, 1e-9), 0.5)
    F["rng_bps"] = (np.log(hi) - np.log(lo)) * 1e4
    tp = (h + l + c) / 3
    cpv = s(tp * v).groupby(g).cumsum().values
    cv = s(v).groupby(g).cumsum().values
    vwap = np.where(cv > 0, cpv / np.maximum(cv, 1e-9), c)
    F["vwap_d"] = (np.log(c) - np.log(vwap)) * 1e4
    # abnormal volume vs same slot over previous 20 sessions (median), cumulative volume ratio
    df = pd.DataFrame({"sid": sess_id, "lab": lab, "v": v, "cv": cv})
    med = df.groupby("lab").v.transform(lambda x: x.shift(1).rolling(20, min_periods=5).median())
    F["vol_ab"] = np.log((v + 1) / (med.values + 1))
    mcv = df.groupby("lab").cv.transform(lambda x: x.shift(1).rolling(20, min_periods=5).mean())
    F["cvol_ab"] = np.log((cv + 1) / (mcv.values + 1))
    # time of day (minutes since 09:00, lunch removed)
    mins = b.index.hour.values * 60 + b.index.minute.values
    F["tod"] = np.where(mins >= 780, mins - 780 + 150, mins - 540)
    # daily context from previous completed sessions
    dc = pd.Series(last_close)
    dret = np.log(dc).diff() * 1e4
    F["ret_d1"] = dret.shift(1).values[sess_id]
    F["ret_d5"] = dret.rolling(5).sum().shift(1).values[sess_id]
    F["ret_d20"] = dret.rolling(20).sum().shift(1).values[sess_id]
    drv = (r1.groupby(g).apply(lambda x: np.sqrt(np.nansum(x.values ** 2)))).reindex(range(len(starts)))
    F["rv_d20"] = drv.rolling(20, min_periods=5).mean().shift(1).values[sess_id]
    F["rv_rel"] = F["rv12"] * np.sqrt(54) / F["rv_d20"]
    # basis vs VN30 index (raw futures close vs spot close at the same 5m stamp)
    ix = data.idx5
    ixc = ix.c[~ix.index.duplicated(keep="last")].reindex(b.index).values
    raw = b.raw_c.values
    basis = np.where(np.isfinite(ixc) & ~atc, (raw - ixc) / ixc * 1e4, np.nan)
    F["basis"] = basis
    bs = pd.Series(basis)
    F["basis_ch6"] = (bs - bs.shift(6)).values.copy()
    F["basis_ch6"][pos_in_day < 6] = np.nan
    dbasis = bs.groupby(g).mean().reindex(range(len(starts)))
    F["basis_rel"] = basis - dbasis.rolling(20, min_periods=5).mean().shift(1).values[sess_id]
    ixr = np.log(pd.Series(ixc)).diff(3).values.copy() * 1e4
    ixr[pos_in_day < 3] = np.nan
    F["idx_r3"] = ixr
    F["lead"] = F["r3"] - ixr
    # days to expiry (calendar days to next 3rd Thursday)
    dts = pd.DatetimeIndex(date[starts])
    exp = []
    for d in dts:
        e = vnf._third_thursday(d.year, d.month)
        if d > e:
            y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
            e = vnf._third_thursday(y, m)
        exp.append((e - d).days)
    F["dte"] = np.asarray(exp, float)[sess_id]
    X = pd.DataFrame(F, index=b.index).astype(np.float32)
    return X


def labels(data: vnf.Data, H):
    """Forward return (bps) from open of bar i+1 to open of the exit bar (min(i+1+H, 14:25 bar))."""
    b = data.bars
    lab = b.index.strftime("%H:%M").values
    date = b.date.values
    o = b.o.values
    n = len(b)
    y = np.full(n, np.nan)
    first = np.r_[True, date[1:] != date[:-1]]
    starts = np.r_[np.where(first)[0], n]
    for s, e in zip(starts[:-1], starts[1:]):
        ex = np.where(lab[s:e] == "14:25")[0]
        if not len(ex):
            continue
        xe = s + ex[0]
        for i in range(s, xe - 1):
            j = min(i + 1 + H, xe) if H > 0 else xe
            y[i] = (np.log(o[j]) - np.log(o[i + 1])) * 1e4
    return y


def decision_mask(b):
    lab = b.index.strftime("%H:%M")
    return np.asarray((lab >= "09:15") & (lab <= "14:15") & ~b.atc.values)


# ----------------------------------------------------------------------------- model
def _fit(Xtr, ytr, cfg):
    import lightgbm as lgb
    key_src = Xtr.tobytes() + ytr.tobytes() + repr(sorted(cfg.items())).encode()
    key = hashlib.sha1(key_src).hexdigest()
    if key in _MEM:
        return _MEM[key]
    path = os.path.join(CACHE_DIR, key + ".pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            m = pickle.load(f)
        _MEM[key] = m
        return m
    lo, hi = np.percentile(ytr, [1, 99])
    yc = np.clip(ytr, lo, hi)
    m = lgb.LGBMRegressor(objective="huber", alpha=float(np.std(yc)), n_estimators=cfg["n_est"],
                          learning_rate=cfg["lr"], num_leaves=cfg["leaves"],
                          min_child_samples=cfg["min_child"], subsample=0.7, subsample_freq=1,
                          colsample_bytree=0.7, reg_lambda=10.0, random_state=SEED, num_threads=1,
                          deterministic=True, force_row_wise=True, verbose=-1)
    m.fit(Xtr, yc)
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = path + f".{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        pickle.dump(m, f)
    os.replace(tmp, path)
    _MEM[key] = m
    return m


def z_empty(n):
    return np.full(n, np.nan)


def predict_z(data: vnf.Data, cfg):
    b = data.bars
    X = features(data)
    y = labels(data, cfg["H"])
    dm = decision_mask(b)
    sessions = pd.DatetimeIndex(sorted(b.date.unique()))
    dates = b.date.values
    qstarts = pd.date_range(FIRST_REFIT, sessions[-1], freq="QS")
    if not len(qstarts):
        return z_empty(len(b))
    qstarts = qstarts.append(pd.DatetimeIndex([qstarts[-1] + pd.DateOffset(months=3)]))
    z = np.full(len(b), np.nan)
    Xv = X.values
    for qa, qb in zip(qstarts[:-1], qstarts[1:]):
        test_sess = sessions[(sessions >= qa) & (sessions < qb)]
        if not len(test_sess):
            continue
        refit = test_sess[0]
        prior = sessions[sessions < refit]
        if len(prior) <= EMBARGO + 200:
            continue
        last_train = prior[-1 - EMBARGO]
        tr = dm & (dates <= last_train) & np.isfinite(y)
        m = _fit(np.ascontiguousarray(Xv[tr]), y[tr].astype(np.float64), cfg)
        # scale: std of in-sample predictions over the last 250 training sessions
        rec = tr & (dates > prior[max(0, len(prior) - 1 - EMBARGO - 250)])
        sc = float(np.std(m.predict(Xv[rec])))
        te = dm & (dates >= test_sess[0]) & (dates <= test_sess[-1])
        if te.any():
            z[te] = m.predict(Xv[te]) / max(sc, 1e-9)
    return z


def make_positions(cfg):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        z = predict_z(data, cfg)
        lab = b.index.strftime("%H:%M").values
        date = b.date.values
        n = len(b)
        pos = np.zeros(n)
        H, K = cfg["H"], cfg["K"]
        p, expiry = 0.0, -1
        for i in range(n):
            if i == 0 or date[i] != date[i - 1]:
                p, expiry = 0.0, -1
            if lab[i] >= "14:20" or b.atc.values[i]:
                p = 0.0
            elif np.isfinite(z[i]) and abs(z[i]) > K:
                p, expiry = float(np.sign(z[i])), i + (H if H > 0 else 10 ** 9)
            elif i >= expiry:
                p = 0.0
            pos[i] = p
        return vnf.intraday_flat(b, pd.Series(pos, index=b.index))
    return positions


positions = make_positions(CFG)

if __name__ == "__main__":
    out = vnf.run("S03", "LightGBM intraday forecast (walk-forward, quarterly refit)", positions,
                  meta={"family": "ML return forecast (GBM)", "year": 2020, "cfg": CFG,
                        "params_from": "dev_eval on PRE", "trial_count": TRIALS},
                  variants={
                      "H6_K0.75_leaves15": make_positions(dict(CFG, K=0.75, n_est=300, leaves=15)),
                      "H6_K1.0_leaves15": make_positions(dict(CFG, n_est=300, leaves=15)),
                      "H12_K1.0_leaves15": make_positions(dict(CFG, H=12, n_est=300, leaves=15)),
                  },
                  n_cuts=6)
    print(vnf.summary_line(out))
