"""Chạy engine phân tích của services/analysis (nguyên bản) tại một phiên chốt bất kỳ."""
import csv
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "analysis"))
from app import deep, scoring  # noqa: E402

LOOKBACK = deep.LOOKBACK_DAYS
_orig_quality = deep.data_quality
# Ngày kiểm tra độ mới của dữ liệu là chính phiên chốt, không phải ngày chạy lệnh.
deep.data_quality = lambda bars, today=None: _orig_quality(
    bars, today=date.fromisoformat(str(bars[-1]["date"])[:10]))


def load(symbol: str) -> list[dict]:
    with open(Path(os.environ["WEEKLY_DATA_DIR"]) / f"{symbol}.csv") as f:
        rows = [{"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}}
                for r in csv.DictReader(f)]
    if symbol != "VNINDEX":
        for r in rows:
            for k in ("open", "high", "low", "close"):
                r[k] = round(r[k] * 1000.0, 2)
    return rows


def week_ends(bars: list[dict]) -> list[int]:
    """Vị trí phiên cuối của mỗi tuần ISO đã kết thúc."""
    key = [date.fromisoformat(b["date"]).isocalendar()[:2] for b in bars]
    ends = [i for i in range(len(bars) - 1) if key[i] != key[i + 1]]
    if date.fromisoformat(bars[-1]["date"]).weekday() == 4:
        ends.append(len(bars) - 1)
    return ends


def run(symbol: str, bars: list[dict], index: list[dict], exchange: str) -> dict:
    """bars và index kết thúc tại phiên chốt; engine chỉ thấy LOOKBACK phiên cuối."""
    window = bars[-LOOKBACK:]
    idx = [b for b in index if b["date"] <= window[-1]["date"]][-LOOKBACK:]
    invalid = scoring.validate_bars(window)
    if invalid:
        raise ValueError(f"{symbol} {window[-1]['date']}: {invalid}")
    return deep.build_deep_report(symbol, window, idx, scoring.score_symbol(symbol, window, idx), exchange)
