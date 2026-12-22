"""Tải nến ngày từ CafeF vào WEEKLY_DATA_DIR (ngoài repo). Giá không được lưu trong repo.

Dùng: python3 fetch.py FROM TO SYMBOL [SYMBOL...]    (FROM, TO dạng YYYY-MM)
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/PriceHistory.ashx"
OUT = Path(os.environ["WEEKLY_DATA_DIR"])
PAGE = 30


def month_rows(symbol: str, year: int, month: int) -> list[dict]:
    query = urllib.parse.urlencode({
        "Symbol": symbol,
        "StartDate": f"{month:02d}/01/{year}",
        "EndDate": f"{month:02d}/{monthrange(year, month)[1]}/{year}",
        "PageIndex": 1,
        "PageSize": PAGE,
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{URL}?{query}", timeout=40) as response:
                rows = json.load(response)["Data"]["Data"]
            break
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    out = []
    for r in rows:
        d, m, y = r["Ngay"].split("/")
        # Cửa sổ ngoài lịch sử của mã trả về dữ liệu mới nhất thay vì rỗng.
        if (int(y), int(m)) != (year, month):
            continue
        close, adj = float(r["GiaDongCua"]), float(r["GiaDieuChinh"])
        if close <= 0 or adj <= 0:
            continue
        k = adj / close
        ohl = [float(r[f] or 0) or close for f in ("GiaMoCua", "GiaCaoNhat", "GiaThapNhat")]
        o, h, l = ohl[0], max(*ohl, close), min(*ohl, close)
        out.append({"date": f"{y}-{m}-{d}", "open": round(o * k, 5), "high": round(h * k, 5),
                    "low": round(l * k, 5), "close": round(adj, 5), "volume": float(r["KhoiLuongKhopLenh"] or 0)})
    return out


def fetch(symbol: str, months: list[tuple[int, int]]) -> str:
    rows = {r["date"]: r for y, m in months for r in month_rows(symbol, y, m)}
    with open(OUT / f"{symbol}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["date", "open", "high", "low", "close", "volume"])
        w.writeheader()
        w.writerows(rows[d] for d in sorted(rows))
    return f"{symbol} {len(rows)}"


def main() -> None:
    (y0, m0), (y1, m1) = (map(int, a.split("-")) for a in sys.argv[1:3])
    months = [(y, m) for y in range(y0, y1 + 1) for m in range(1, 13) if (y0, m0) <= (y, m) <= (y1, m1)]
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda s: fetch(s, months), sys.argv[3:]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
