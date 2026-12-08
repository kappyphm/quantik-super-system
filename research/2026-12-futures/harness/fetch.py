"""Download VN30F / index / VN30 constituent bars from the DNSE chart API into DATA_DIR."""
import os, sys, time, requests, pandas as pd

B = "https://api.dnse.com.vn/chart-api/v2/ohlcs/"
DATA = os.environ.get("VN_DATA_DIR", "/tmp/claude-0/s/056851791734/scratchpad/data")
START = 1540000000  # 2018-10-20
NOW = int(time.time())

VN30 = ["ACB", "BCM", "BID", "CTG", "DGC", "FPT", "GAS", "GVR", "HDB", "HPG", "LPB", "MBB", "MSN", "MWG",
        "PLX", "SAB", "SHB", "SSB", "SSI", "STB", "TCB", "TPB", "VCB", "VHM", "VIB", "VIC", "VJC", "VNM", "VPB", "VRE"]


def fetch(kind, sym, res, a, b):
    for k in range(4):
        try:
            d = requests.get(B + kind, params={"from": a, "to": b, "symbol": sym, "resolution": res}, timeout=120).json()
            return pd.DataFrame({c: d.get(c, []) for c in "tohlcv"})
        except Exception:
            time.sleep(2 ** k)
    return pd.DataFrame({c: [] for c in "tohlcv"})  # the API serves only part of the history for some series


def series(kind, sym, res, start=START):
    step = 86400 * (150 if res == "1" else 400 if res in ("5", "15") else 3000)
    parts, a = [], start
    while a < NOW:
        parts.append(fetch(kind, sym, res, a, min(a + step, NOW)))
        a += step
        time.sleep(0.25)
    df = pd.concat(parts).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    return df


def main():
    os.makedirs(DATA, exist_ok=True)
    jobs = []
    for sym in ("VN30F1M", "VN30F2M"):
        for r in ("1D", "1H", "15", "5", "1"):
            jobs.append(("derivative", sym, r))
    for sym in ("VN30", "VNINDEX"):
        for r in ("1D", "15", "5", "1"):
            jobs.append(("index", sym, r))
    for s in VN30:
        for r in ("1D", "5"):
            jobs.append(("stock", s, r))
    for kind, sym, r in jobs:
        out = f"{DATA}/{sym}_{r}.csv"
        if os.path.exists(out):
            continue
        df = series(kind, sym, r)
        df.to_csv(out, index=False)
        print(sym, r, len(df), flush=True)


if __name__ == "__main__":
    main()
