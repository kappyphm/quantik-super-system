"""S02: Regime switching with a Statistical Jump Model (Shu, Yu & Mulvey 2024; Nystrup et al. 2020/2021).

Features (from VNINDEX daily log returns, history since 2000 via data.vni_d_long):
  downside deviation EWM hl=10, Sortino EWM hl=20, Sortino EWM hl=60.
Fit: 2-state jump model (k-means style loss + jump penalty lambda), coordinate descent with
dynamic programming, several seeded k-means++ inits. Refit every 6 months (first session of Jan/Jul)
on a rolling window of TRAIN_DAYS sessions that end strictly before the refit date. Standardisation
uses the training window mean/std only.
Online state: forward DP recursion (filtered state = argmin of the value function at day t) with the
parameters of the latest refit, started at the beginning of that fit's training window.
Daily position on VN30F1M (decided at ATC, filled next open): bull -> +1, bear -> BEAR_POS.
"""
import sys, os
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


LAM = 50.0
POS_MAP = (0.0, 1.0)
positions = make_positions(LAM, POS_MAP)


if __name__ == "__main__":
    out = vnf.run("S02", "Statistical jump model regime (long/short)", positions,
                  meta={"family": "regime switching, statistical jump model", "year": 2024,
                        "lam": LAM, "pos_map": POS_MAP, "train_days": TRAIN_DAYS})
    print(vnf.summary_line(out))
