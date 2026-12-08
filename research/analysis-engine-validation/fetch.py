"""Download daily bars for the symbols in symbols.json and VNINDEX from the DNSE chart API.

Files go to VALIDATION_DATA_DIR (outside the repo: price data is never stored in git).
"""
import json, os, time
from pathlib import Path

import pandas as pd
import requests

API = "https://api.dnse.com.vn/chart-api/v2/ohlcs/"
OUT = Path(os.environ.get("VALIDATION_DATA_DIR", "/tmp/analysis-validation-data"))
START = 1514764800  # 2018-01-01


def get(kind, symbol):
    now = int(time.time())
    for attempt in range(3):
        try:
            d = requests.get(API + kind, params={"symbol": symbol, "resolution": "1D", "from": START, "to": now}, timeout=60).json()
            return pd.DataFrame({c: d.get(c, []) for c in "tohlcv"})
        except Exception:
            time.sleep(2 ** attempt)
    return pd.DataFrame({c: [] for c in "tohlcv"})


def main():
    (OUT / "eq").mkdir(parents=True, exist_ok=True)
    symbols = json.load(open(Path(__file__).with_name("symbols.json")))
    get("index", "VNINDEX").to_csv(OUT / "VNINDEX.csv", index=False)
    for symbol in symbols:
        target = OUT / "eq" / f"{symbol}.csv"
        if not target.exists():
            get("stock", symbol).to_csv(target, index=False)
            time.sleep(0.15)


if __name__ == "__main__":
    main()
