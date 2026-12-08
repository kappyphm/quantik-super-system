"""S02: Regime switching with a Statistical Jump Model (Shu, Yu & Mulvey 2024; Nystrup et al. 2020/2021).

Features (from VNINDEX daily log returns, history since 2000 via data.vni_d_long):
  downside deviation EWM hl=10, Sortino EWM hl=20, Sortino EWM hl=60.
Fit: 2-state jump model (k-means style loss + jump penalty lambda), coordinate descent with
dynamic programming, several seeded k-means++ inits. Refit every 6 months (first session of Jan/Jul)
on a rolling window of TRAIN_DAYS sessions that end strictly before the refit date. Standardisation
uses the training window mean/std only.
Online state: forward DP recursion (filtered state = argmin of the value function at day t) with the
parameters of the latest refit, started at the beginning of that fit's training window.
Daily position on VN30F1M (decided at ATC, filled next open): pos_map[rank of filtered regime].
Benchmark variant: 2-state Gaussian HMM on daily log returns, same refit schedule, causal forward
filter, bear if filtered P(bear) > 0.5.
"""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

TRAIN_DAYS = 3000
DATA_START = "2006-01-01"     # skip the thin early VNINDEX years
N_INIT = 10
MAX_ITER = 30
SEED = 0


# ----------------------------------------------------------------------------- features
def features(close: pd.Series) -> pd.DataFrame:
    r = np.log(close).diff().dropna()
    neg2 = (np.minimum(r, 0.0) ** 2)
    f = {}
    dd10 = np.sqrt(neg2.ewm(halflife=10).mean())
    f["dd10"] = np.log(dd10 + 1e-6)
    for hl in (20, 60):
        m = r.ewm(halflife=hl).mean()
        dd = np.sqrt(neg2.ewm(halflife=hl).mean())
        f[f"sor{hl}"] = m / (dd + 1e-6)
    out = pd.DataFrame(f)
    out["ret"] = r
    return out


# ----------------------------------------------------------------------------- jump model
def dp_states(X, theta, lam):
    """Viterbi-style DP for min sum 0.5||x_t-theta_s||^2 + lam*1[s_t != s_{t-1}]."""
    L = 0.5 * ((X[:, None, :] - theta[None, :, :]) ** 2).sum(-1)    # T x K
    T, K = L.shape
    V = L[0].copy()
    back = np.zeros((T, K), dtype=np.int64)
    for t in range(1, T):
        best = V.min()
        jb = int(V.argmin())
        stay = V
        sw = best + lam
        choose_stay = stay <= sw
        back[t] = np.where(choose_stay, np.arange(K), jb)
        V = np.where(choose_stay, stay, sw) + L[t]
    s = np.empty(T, dtype=np.int64)
    s[-1] = int(V.argmin())
    obj = float(V.min())
    for t in range(T - 1, 0, -1):
        s[t - 1] = back[t, s[t]]
    return s, obj


def filtered_states(X, theta, lam):
    """Online (causal) state: argmin of the forward value function at every t."""
    L = 0.5 * ((X[:, None, :] - theta[None, :, :]) ** 2).sum(-1)
    T, K = L.shape
    out = np.empty(T, dtype=np.int64)
    V = L[0].copy()
    out[0] = int(V.argmin())
    for t in range(1, T):
        V = np.minimum(V, V.min() + lam) + L[t]
        V = V - V.min()
        out[t] = int(V.argmin())
    return out


def kmeanspp(X, K, rng):
    c = [X[rng.integers(len(X))]]
    for _ in range(1, K):
        d = np.min(((X[:, None, :] - np.array(c)[None]) ** 2).sum(-1), axis=1)
        c.append(X[rng.choice(len(X), p=d / d.sum())])
    return np.array(c)


def fit_jm(X, lam, K=2, seed=SEED):
    rng = np.random.default_rng(seed)
    best = (np.inf, None, None)
    for _ in range(N_INIT):
        theta = kmeanspp(X, K, rng)
        prev = None
        for _ in range(MAX_ITER):
            s, obj = dp_states(X, theta, lam)
            if prev is not None and np.array_equal(s, prev):
                break
            prev = s
            for k in range(K):
                if (s == k).any():
                    theta[k] = X[s == k].mean(0)
        if obj < best[0]:
            best = (obj, theta.copy(), s.copy())
    return best[1], best[2]


# ----------------------------------------------------------------------------- strategy
_CACHE = {}


def regime_series(data, lam, train_days=TRAIN_DAYS, K=2):
    """Daily regime rank (0 = lowest in-sample mean return) indexed by VNINDEX dates, causal."""
    v = data.vni_d_long.c
    v = v[v.index >= DATA_START]
    F = features(v).iloc[60:]                 # warm-up of the EWMs
    cols = ["dd10", "sor20", "sor60"]
    dates = F.index
    first_trade = data.bars.index[0].normalize() if len(data.bars) else dates[-1]
    refits = []
    for y in range(first_trade.year, dates[-1].year + 1):
        for m in (1, 7):
            later = dates[dates >= pd.Timestamp(y, m, 1)]
            if len(later):
                refits.append(later[0])
    refits = [r for r in refits if r <= dates[-1]]
    # first refit must cover the start of trading
    pre = dates[dates < first_trade]
    if len(pre) and (not refits or refits[0] > first_trade):
        refits = [first_trade if first_trade in dates else dates[dates >= first_trade][0]] + refits
    bear = pd.Series(np.nan, index=dates)
    Xall = F[cols].values
    for i, rd in enumerate(refits):
        pos_rd = dates.get_loc(rd)
        a = max(0, pos_rd - train_days)
        if pos_rd - a < 500:
            continue
        key = (lam, train_days, K, rd, dates[a], len(dates[:pos_rd]))
        if key not in _CACHE:
            Xtr = Xall[a:pos_rd]
            mu, sd = Xtr.mean(0), Xtr.std(0)
            Z = (Xtr - mu) / sd
            theta, s = fit_jm(Z, lam, K=K)
            r = F.ret.values[a:pos_rd]
            m = [r[s == k].mean() if (s == k).any() else -np.inf for k in range(K)]
            rank = np.argsort(np.argsort(m))          # state -> rank by mean return
            _CACHE[key] = (mu, sd, theta, rank)
        mu, sd, theta, rank = _CACHE[key]
        end = dates.get_loc(refits[i + 1]) if i + 1 < len(refits) else len(dates)
        Zrun = (Xall[a:end] - mu) / sd
        st = filtered_states(Zrun, theta, lam)
        seg = rank[st].astype(float)[pos_rd - a:]
        bear.iloc[pos_rd:end] = seg
    return bear


def make_positions(lam=50.0, pos_map=(0.0, 1.0), train_days=TRAIN_DAYS):
    """pos_map[i] = VN30F1M position when the filtered regime has mean-return rank i."""
    K = len(pos_map)
    pm = np.asarray(pos_map, float)

    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        rg = regime_series(data, lam, train_days, K).dropna()
        sessions = pd.DatetimeIndex(b.date.unique())
        rg = rg.reindex(sessions)            # VNINDEX day missing -> keep previous decision
        ok = rg.notna().values
        vals = np.full(len(rg), np.nan)
        vals[ok] = pm[rg.values[ok].astype(int)]
        dp = pd.Series(vals, index=sessions)
        dp = dp.ffill().fillna(0.0)
        return vnf.daily_to_bars(b, dp)
    return positions


# ----------------------------------------------------------------------------- HMM benchmark
_HCACHE = {}


def hmm_bear(data, train_days=TRAIN_DAYS):
    from hmmlearn.hmm import GaussianHMM
    from scipy.stats import norm
    v = data.vni_d_long.c
    v = v[v.index >= DATA_START]
    r = np.log(v).diff().dropna()
    dates = r.index
    first_trade = data.bars.index[0].normalize()
    refits = []
    for y in range(first_trade.year, dates[-1].year + 1):
        for m in (1, 7):
            later = dates[dates >= pd.Timestamp(y, m, 1)]
            if len(later):
                refits.append(later[0])
    out = pd.Series(np.nan, index=dates)
    x = r.values
    for i, rd in enumerate(refits):
        p = dates.get_loc(rd)
        a = max(0, p - train_days)
        key = (train_days, rd, dates[a])
        if key not in _HCACHE:
            mdl = GaussianHMM(n_components=2, covariance_type="diag", n_iter=200, random_state=SEED)
            mdl.fit(x[a:p].reshape(-1, 1))
            mu = mdl.means_.ravel(); sd = np.sqrt(mdl.covars_.ravel())
            _HCACHE[key] = (mdl.startprob_.copy(), mdl.transmat_.copy(), mu, sd, int(np.argmin(mu)))
        pi, A, mu, sd, bk = _HCACHE[key]
        end = dates.get_loc(refits[i + 1]) if i + 1 < len(refits) else len(dates)
        f = pi.copy()
        probs = np.empty(end - a)
        for t, xt in enumerate(x[a:end]):
            if t:
                f = f @ A
            f = f * norm.pdf(xt, mu, sd)
            f = f / f.sum()
            probs[t] = f[bk]
        out.iloc[p:end] = (probs[p - a:] > 0.5).astype(float)
    return out


def make_hmm_positions(train_days=TRAIN_DAYS):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        bear = hmm_bear(data, train_days).dropna()
        sessions = pd.DatetimeIndex(b.date.unique())
        dp = pd.Series(np.where(bear.reindex(sessions).values == 1, 0.0, 1.0), index=sessions)
        dp[bear.reindex(sessions).isna().values] = np.nan
        return vnf.daily_to_bars(b, dp.ffill().fillna(0.0))
    return positions


def buy_and_hold(data: vnf.Data) -> pd.Series:
    b = data.bars
    return vnf.daily_to_bars(b, pd.Series(1.0, index=pd.DatetimeIndex(b.date.unique())))


LAM = 10.0
POS_MAP = (0.0, 1.0)
positions = make_positions(LAM, POS_MAP)


if __name__ == "__main__":
    import logging
    logging.getLogger("hmmlearn").setLevel(logging.ERROR)
    variants = {"jm_long_short": make_positions(LAM, (-1.0, 1.0)),
                "jm_k3_flat_long_long": make_positions(LAM, (0.0, 1.0, 1.0)),
                "hmm_long_flat": make_hmm_positions(),
                "buy_and_hold": buy_and_hold}
    out = vnf.run("S02", "Statistical jump model regime (long/flat)", positions, variants=variants,
                  meta={"family": "regime switching, statistical jump model", "year": 2024,
                        "lam": LAM, "pos_map": POS_MAP, "train_days": TRAIN_DAYS, "trial_count": 17,
                        "params_from": "dev_eval on PRE: lam in {5,10,25,50,100}, K in {2,3}, window {1500,3000,5000}"})
    print(vnf.summary_line(out))
