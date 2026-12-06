"""Vietnamese exchange rules shared by every Screening path: exchange names,
daily price limits, price units and the bar checks built on them."""
from __future__ import annotations

# Daily price limits by exchange. A close-to-close move beyond the limit (plus
# a rounding allowance) cannot be a real session on unadjusted-free data, so it
# marks a corporate action that was not adjusted or a bad bar.
PRICE_LIMITS = {"HOSE": 0.07, "HNX": 0.10, "UPCOM": 0.15}
WIDEST_PRICE_LIMIT = max(PRICE_LIMITS.values())
PRICE_LIMIT_EPS = 0.005
# Close at the high with a move of at least 97% of the limit: buyers could not
# fill at the close, so the symbol is not executable on the long side.
CEILING_LOCK_FRACTION = 0.97
_EXCHANGE_ALIASES = {"HSX": "HOSE", "HOSE": "HOSE", "HNX": "HNX", "UPCOM": "UPCOM", "UPC": "UPCOM"}


def normalize_exchange(exchange: str | None) -> str | None:
    if not exchange:
        return None
    return _EXCHANGE_ALIASES.get(str(exchange).strip().upper())


def price_unit_vnd(bars: list[dict]) -> float:
    """VND per price unit. DNSE equity prices arrive in thousand VND (FPT near
    60.6, not 60600); a median close below 1000 is read as thousand VND."""
    closes = sorted(float(b["close"]) for b in bars)
    if not closes:
        return 1.0
    return 1000.0 if closes[len(closes) // 2] < 1000 else 1.0


def max_abs_daily_move(bars: list[dict]) -> float:
    closes = [float(b["close"]) for b in bars]
    moves = [abs(closes[i] / closes[i - 1] - 1) for i in range(1, len(closes)) if closes[i - 1] > 0]
    return max(moves, default=0.0)


def has_bad_bar(bars: list[dict], exchange: str | None) -> bool:
    limit = PRICE_LIMITS.get(exchange or "", WIDEST_PRICE_LIMIT)
    return max_abs_daily_move(bars) > limit + PRICE_LIMIT_EPS


def is_ceiling_locked(bars: list[dict], exchange: str | None) -> bool | None:
    """Whether the last session closed locked at the ceiling. None when the
    exchange (and so the limit) is unknown."""
    limit = PRICE_LIMITS.get(exchange or "")
    if limit is None or len(bars) < 2:
        return None
    last, prev = bars[-1], bars[-2]
    if float(prev["close"]) <= 0:
        return None
    move = float(last["close"]) / float(prev["close"]) - 1
    return float(last["close"]) >= float(last["high"]) and move >= CEILING_LOCK_FRACTION * limit
