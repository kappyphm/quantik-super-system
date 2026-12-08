"""Library of intraday VN30F strategies shown to Pro users for monitoring.

Every entry runs on the same 5-minute front-month bars and the same cost model
(``OrbParams``). ``status`` follows the validation in
``research/2026-12-futures-committee`` (ADR 0018):

* ``reference``: the rule the desk follows; out-of-sample edge is real but it
  has not passed every validation gate.
* ``experimental``: better than the reference on the development window, not
  shown to be better out of sample. Users can study and backtest it; it is not
  presented as a trading signal.

No strategy currently carries ``validated``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from .intraday import IntradayBar
from .orb import OrbParams, OrbTrade, orb_today, orb_trades

AFTERNOON = OrbParams(range_start="13:00")


@dataclass(frozen=True)
class StrategySpec:
    id: str
    name: str
    status: str  # "reference" | "experimental"
    params: OrbParams
    card_id: str
    evidence: dict = field(default_factory=dict)
    trades_fn: Callable[[Sequence[IntradayBar]], list[OrbTrade]] | None = None
    today_fn: Callable[[Sequence[IntradayBar]], dict] | None = None

    def trades(self, bars: Sequence[IntradayBar]) -> list[OrbTrade]:
        return self.trades_fn(bars) if self.trades_fn else orb_trades(bars, self.params)

    def today(self, bars: Sequence[IntradayBar]) -> dict:
        return self.today_fn(bars) if self.today_fn else {**orb_today(bars, self.params), "leg": "morning"}


def orb_with_afternoon_addon(bars: Sequence[IntradayBar]) -> list[OrbTrade]:
    """Morning ORB15 plus an afternoon ORB (range 13:00-13:15), causal per session:

    * the afternoon leg is skipped while a morning trade is open at its entry;
    * once the afternoon leg has entered, a later morning breakout is not taken.
    """
    morning = {t.session: t for t in orb_trades(bars)}
    afternoon = {t.session: t for t in orb_trades(bars, AFTERNOON)}
    out = []
    for session in sorted(set(morning) | set(afternoon)):
        m, a = morning.get(session), afternoon.get(session)
        if m and a:
            if m.entry_label < a.entry_label:
                out.append(m)
                if m.exit_label <= a.entry_label:
                    out.append(a)
            else:
                out.append(a)
        else:
            out.append(m or a)
    return out


def today_with_afternoon_addon(bars: Sequence[IntradayBar]) -> dict:
    """Live state under the same causal rule as ``orb_with_afternoon_addon``."""
    morning = {**orb_today(bars), "leg": "morning"}
    afternoon = {**orb_today(bars, AFTERNOON), "leg": "afternoon"}
    m_in = morning["state"] in ("long", "short", "exited")
    a_in = afternoon["state"] in ("long", "short", "exited")
    if not a_in:
        return morning
    if not m_in or afternoon["signal_label"] <= morning["signal_label"]:
        return afternoon  # the afternoon leg entered first; the morning leg is no longer taken
    if morning["exit_label"] and afternoon["entry_label"] and morning["exit_label"] <= afternoon["entry_label"]:
        return afternoon
    return morning


# Evidence: DEV = sessions before 2024-07-01, holdout = from 2024-07-01; Sharpe of the
# daily P&L including flat days, 1 tick slippage; "manual" = 5-minute delay and 2 ticks.
LIBRARY: tuple[StrategySpec, ...] = (
    StrategySpec(
        "orb15", "Phá biên mở cửa 15 phút", "reference", OrbParams(), "strategy_orb15",
        {"dev_sharpe": 1.78, "dev_nw_t": 4.37, "holdout_sharpe": 1.58, "holdout_nw_t": 2.52,
         "holdout_manual_sharpe": 1.12},
    ),
    StrategySpec(
        "orb15_atr_trail", "ORB15 · cắt lỗ dời theo ATR", "experimental", OrbParams(trail_atr_k=1.0),
        "strategy_orb15_atr_trail",
        {"dev_sharpe": 2.03, "dev_nw_t": 5.16, "holdout_sharpe": 1.96, "holdout_nw_t": 2.97,
         "holdout_manual_sharpe": 1.46},
    ),
    StrategySpec(
        "orb15_atr_trail_sized", "ORB15 · cắt lỗ dời theo ATR · khối lượng theo độ rộng biên", "experimental",
        OrbParams(trail_atr_k=1.0, size_by_range=True), "strategy_orb15_atr_trail_sized",
        {"dev_sharpe": 2.34, "dev_nw_t": 6.02, "holdout_sharpe": 1.64, "holdout_nw_t": 2.54,
         "holdout_manual_sharpe": 1.15},
    ),
    StrategySpec(
        "orb15_afternoon_addon", "ORB15 · thêm phá biên phiên chiều", "experimental", OrbParams(),
        "strategy_orb15_afternoon_addon",
        {"dev_sharpe": 1.99, "dev_nw_t": 4.88, "holdout_sharpe": 1.70, "holdout_nw_t": 2.74,
         "holdout_manual_sharpe": 1.25},
        trades_fn=orb_with_afternoon_addon, today_fn=today_with_afternoon_addon,
    ),
)

BY_ID = {s.id: s for s in LIBRARY}
REFERENCE = BY_ID["orb15"]
