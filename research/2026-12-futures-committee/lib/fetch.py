import requests, time, pandas as pd, sys
B = "https://api.dnse.com.vn/chart-api/v2/ohlcs/"
now = int(time.time())
def fetch(kind, sym, r, f, t):
    for k in range(4):
        try:
            d = requests.get(B + kind, params={'from': f, 'to': t, 'symbol': sym, 'resolution': r}, timeout=120).json()
            return pd.DataFrame({k2: d[k2] for k2 in 'tohlcv'})
        except Exception as e:
            time.sleep(2 * (k + 1)); err = e
    raise err
jobs = [('derivative', 'VN30F1M', 'f1'), ('derivative', 'VN30F2M', 'f2'), ('index', 'VN30', 'idx')]
for kind, sym, tag in jobs:
    for r in ['1D', '5', '1']:
        step = 86400 * (60 if r == '1' else 365)
        a, parts = 1540000000, []
        while a < now:
            parts.append(fetch(kind, sym, r, a, min(a + step, now))); a += step; time.sleep(.3)
        df = pd.concat(parts).drop_duplicates('t').sort_values('t')
        df.to_csv(f"data/{tag}_{r}.csv", index=False); print(tag, r, len(df), flush=True)
