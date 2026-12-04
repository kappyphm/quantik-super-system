"""Kiểm toán chất lượng dữ liệu (FAIL cứng + điểm trừ như bộ phân tích gốc) và cờ khoá trần/sàn."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from quantik_analysis.market_rules import price_limit_pct

REQUIRED_COLUMNS = ("open", "high", "low", "close", "volume")
LOCK_TOLERANCE = 0.001


@dataclass(frozen=True)
class QualityReport:
    status: str  # PASS | WARN | FAIL
    score: float
    issues: tuple[str, ...] = ()
    fail_reasons: tuple[str, ...] = ()
    n_rows: int = 0
    n_lock_ceiling: int = 0
    n_lock_floor: int = 0
    last_day_lock: int = 0  # +1 khoá trần, -1 khoá sàn, 0 không
    details: dict = field(default_factory=dict)


def normalize_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Chuẩn hoá tên cột, sắp theo ngày, bỏ ngày trùng (giữ dòng cuối)."""
    out = df.copy()
    out.columns = [str(c).lower() for c in out.columns]
    out = out.sort_index()
    return out[~out.index.duplicated(keep="last")]


def lock_flags(df: pd.DataFrame, exchange: str) -> pd.Series:
    """+1 khoá trần (r >= biên độ-0,1% và close==high), -1 khoá sàn, 0 còn lại."""
    lim = price_limit_pct(exchange)
    r = df["close"].pct_change()
    up = (r >= lim - LOCK_TOLERANCE) & (df["close"] >= df["high"] - 1e-9)
    down = (r <= -(lim - LOCK_TOLERANCE)) & (df["close"] <= df["low"] + 1e-9)
    return pd.Series(np.where(up, 1, np.where(down, -1, 0)), index=df.index, dtype=int)


def _fail(reasons: list[str], n: int) -> QualityReport:
    return QualityReport("FAIL", 0.0, tuple(reasons), tuple(reasons), n)


def audit(
    df: pd.DataFrame,
    exchange: str = "HOSE",
    as_of: date | None = None,
    min_history: int = 120,
    max_stale_bdays: int = 5,
) -> QualityReport:
    cols = {str(c).lower() for c in df.columns}
    missing = [c for c in REQUIRED_COLUMNS if c not in cols]
    if missing:
        return _fail([f"MISSING_COLUMNS:{','.join(missing)}"], len(df))
    d = df.copy()
    d.columns = [str(c).lower() for c in d.columns]
    d = d[list(REQUIRED_COLUMNS)]
    fails: list[str] = []
    if not isinstance(d.index, pd.DatetimeIndex):
        return _fail(["INDEX_NOT_DATETIME"], len(d))
    if len(d) == 0:
        return _fail(["EMPTY"], 0)
    values = d.to_numpy(dtype=float, na_value=np.nan)
    if not np.isfinite(values).all():
        fails.append("NON_FINITE_VALUES")
    elif (d["volume"] < 0).any():
        fails.append("NEGATIVE_VOLUME")
    if not d.index.is_monotonic_increasing:
        fails.append("INDEX_NOT_INCREASING")
    if as_of is not None and d.index.max().date() > as_of:
        fails.append("FUTURE_DATA")
    if fails:
        return _fail(fails, len(d))

    score = 100.0
    issues: list[str] = []
    n = len(d)
    if n < min_history:
        score -= 35
        issues.append("SHORT_HISTORY")
    dups = int(d.index.duplicated().sum())
    if dups:
        score -= min(20.0, 2.0 * dups)
        issues.append("DUPLICATE_DATES")
    bad_ohlc = (
        (d["high"] < d[["open", "close", "low"]].max(axis=1))
        | (d["low"] > d[["open", "close", "high"]].min(axis=1))
    ).sum()
    if bad_ohlc:
        score -= min(35.0, 5.0 * int(bad_ohlc))
        issues.append("INVALID_OHLC")
    nonpos = (d[["open", "high", "low", "close"]] <= 0).any(axis=1).sum()
    if nonpos:
        score -= min(40.0, 10.0 * int(nonpos))
        issues.append("NON_POSITIVE_PRICE")
    if (d["volume"].tail(20) == 0).mean() > 0.2:
        score -= 20
        issues.append("ZERO_VOLUME_RATIO")
    uniq = d.index.normalize().unique()
    expected = int(np.busday_count(uniq.min().date(), uniq.max().date())) + 1
    if expected > 0 and (expected - len(uniq)) / expected > 0.15:
        score -= 15
        issues.append("MISSING_SESSIONS")
    stale = None
    if as_of is not None:
        stale = int(np.busday_count(d.index.max().date(), as_of))
        if stale > max_stale_bdays:
            score -= 35
            issues.append("STALE_DATA")
    score = max(0.0, score)
    locks = lock_flags(normalize_frame(d), exchange) if nonpos == 0 else None
    n_up = int((locks == 1).sum()) if locks is not None else 0
    n_dn = int((locks == -1).sum()) if locks is not None else 0
    last = int(locks.iloc[-1]) if locks is not None else 0
    status = "PASS" if score >= 80 else "WARN" if score >= 50 else "FAIL"
    return QualityReport(
        status,
        score,
        tuple(issues),
        (),
        n,
        n_up,
        n_dn,
        last,
        {"stale_bdays": stale, "bad_ohlc_rows": int(bad_ohlc), "duplicate_dates": dups},
    )
