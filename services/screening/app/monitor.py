"""In-run signal monitoring for the published boards.

Each PM run re-scores every symbol as of `horizon` sessions ago from the bars
already in memory and measures how that ranking predicted the realised return
over those sessions. Only cross-sectional aggregates are stored (rank IC,
quintile spread, counts); no per-symbol return or price leaves memory
(docs/decisions/0011-screening-signal-monitoring.md).

Board signals and the sign each one should have when it works:
  overall       overall_score            higher score -> higher return (+)
  distribution  distribution_score       higher score -> lower return  (-)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable

HORIZON = 5
ROLLING_WINDOW = 250
MIN_OBSERVATIONS = 60
DECAY_IC = 0.01
DECAY_T = 1.0
DECAY_PERSISTENCE = 20
MIN_CROSS_SECTION = 20

BOARD_SIGNS = {"overall": 1.0, "distribution": -1.0}

STATUS_INSUFFICIENT = "INSUFFICIENT_HISTORY"
STATUS_OK = "OK"
STATUS_DECAY_WATCH = "DECAY_WATCH"


@dataclass(frozen=True)
class CrossSection:
    board: str
    n: int
    rank_ic: float | None
    quintile_spread: float | None


def average_ranks(values: list[float]) -> list[float]:
    """1-based ranks; ties share the average of the ranks they span."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        shared = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = shared
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    rx, ry = average_ranks(xs), average_ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx == 0 or vy == 0:
        return None
    return cov / math.sqrt(vx * vy)


def quintile_spread(signal: list[float], returns: list[float]) -> float | None:
    """Mean return of the top signal quintile minus the bottom quintile."""
    n = len(signal)
    if n < 5:
        return None
    order = sorted(range(n), key=lambda i: (signal[i], i))
    size = n // 5
    bottom = [returns[i] for i in order[:size]]
    top = [returns[i] for i in order[-size:]]
    return sum(top) / size - sum(bottom) / size


def forward_return(bars: list[dict], horizon: int = HORIZON) -> float | None:
    if len(bars) <= horizon:
        return None
    start = float(bars[-1 - horizon]["close"])
    if start <= 0:
        return None
    return float(bars[-1]["close"]) / start - 1


class CrossSectionCollector:
    """Collects, symbol by symbol, the board signal as of `horizon` sessions ago
    and the realised return since, so no bars have to be retained."""

    def __init__(self, index_bars: list[dict] | None, score: Callable[..., dict[str, Any]], horizon: int = HORIZON):
        self.horizon = horizon
        self.score = score
        self.past_index = index_bars[:-horizon] if index_bars and len(index_bars) > horizon else None
        self.signals: dict[str, list[float]] = {board: [] for board in BOARD_SIGNS}
        self.realised: list[float] = []

    def add(self, symbol: str, bars: list[dict], exchange: str | None) -> None:
        ret = forward_return(bars, self.horizon)
        if ret is None:
            return
        past = self.score(symbol, bars[:-self.horizon], self.past_index, exchange)
        if not past.get("ranking_eligible"):
            return
        self.signals["overall"].append(float(past["overall_score"]))
        self.signals["distribution"].append(float(past["groups"]["distribution"]["score"]))
        self.realised.append(ret)

    def results(self) -> list[CrossSection]:
        n = len(self.realised)
        out = []
        for board in BOARD_SIGNS:
            if n < MIN_CROSS_SECTION:
                out.append(CrossSection(board, n, None, None))
                continue
            signal = self.signals[board]
            out.append(CrossSection(board, n, spearman(signal, self.realised), quintile_spread(signal, self.realised)))
        return out


def newey_west_t(values: list[float], lag: int) -> float | None:
    """t-statistic of the mean with a Bartlett-kernel HAC variance; overlapping
    horizons make consecutive ICs autocorrelated up to `lag`."""
    n = len(values)
    if n < 2:
        return None
    mean = sum(values) / n
    dev = [v - mean for v in values]
    gamma0 = sum(d * d for d in dev) / n
    var = gamma0
    for k in range(1, min(lag, n - 1) + 1):
        gamma = sum(dev[i] * dev[i - k] for i in range(k, n)) / n
        var += 2 * (1 - k / (lag + 1)) * gamma
    if var <= 0:
        return None
    return mean / math.sqrt(var / n)


def rolling_status(aligned_ics: list[float], horizon: int = HORIZON) -> dict[str, Any]:
    """Rolling mean and NW t of sign-aligned IC over the last ROLLING_WINDOW runs.

    `aligned_ics` is oldest first. DECAY_WATCH is informational: it fires when
    the rolling mean stayed below DECAY_IC with t below DECAY_T for the last
    DECAY_PERSISTENCE runs.
    """
    if len(aligned_ics) < MIN_OBSERVATIONS:
        return {"status": STATUS_INSUFFICIENT, "observations": len(aligned_ics)}

    def stats_at(end: int) -> tuple[float, float | None]:
        window = aligned_ics[max(0, end - ROLLING_WINDOW):end]
        return sum(window) / len(window), newey_west_t(window, horizon - 1)

    mean, t = stats_at(len(aligned_ics))
    persistent = len(aligned_ics) - MIN_OBSERVATIONS + 1 >= DECAY_PERSISTENCE and all(
        m < DECAY_IC and (tt is None or tt < DECAY_T)
        for m, tt in (stats_at(end) for end in range(len(aligned_ics) - DECAY_PERSISTENCE + 1, len(aligned_ics) + 1))
    )
    return {
        "status": STATUS_DECAY_WATCH if persistent else STATUS_OK,
        "observations": len(aligned_ics),
        "rolling_mean_ic": round(mean, 6),
        "rolling_t_nw": None if t is None else round(t, 4),
    }
