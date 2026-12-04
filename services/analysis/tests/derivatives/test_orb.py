from datetime import time

import numpy as np
import pandas as pd
import pytest

from quantik_analysis.derivatives.rules import VN30F, FuturesSpec
from quantik_analysis.derivatives.strategies.orb import (
    TRADE_COLUMNS,
    OrbConfig,
    daily_pnl,
    run_orb,
)

LABELS = (
    [f"{h:02d}:{m:02d}" for h in (9, 10) for m in range(0, 60, 5)]
    + [f"11:{m:02d}" for m in range(0, 30, 5)]
    + [f"13:{m:02d}" for m in range(0, 60, 5)]
    + [f"14:{m:02d}" for m in range(0, 30, 5)]
)
NB = len(LABELS)  # 09:00..14:25


def make_day(
    date: str, closes: np.ndarray, wick: float = 0.2, first_open: float | None = None
) -> pd.DataFrame:
    idx = pd.to_datetime([f"{date} {lab}" for lab in LABELS])
    o = np.concatenate(([closes[0] if first_open is None else first_open], closes[:-1]))
    hi = np.maximum(o, closes) + wick
    lo = np.minimum(o, closes) - wick
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": closes}, index=idx)


def trend_day(
    date: str, direction: int, base: float = 1800.0, slope: float = 0.5
) -> pd.DataFrame:
    closes = np.full(NB, base, dtype=float)
    k = np.arange(NB) - 2  # 3 nen dau di ngang
    closes[3:] = base + direction * slope * k[3:]
    return make_day(date, closes, wick=0.2)


def random_walk_bars(n_days: int, seed: int, step: float = 0.5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2020-01-01", periods=n_days)
    frames = []
    for d in days:
        closes = 1800 + np.cumsum(rng.normal(0, step, NB))
        frames.append(
            make_day(d.strftime("%Y-%m-%d"), closes, wick=rng.uniform(0, 0.3))
        )
    return pd.concat(frames)


def test_config_helpers():
    assert OrbConfig.orb15().range_bars == 3 and OrbConfig.orb30().range_bars == 6


@pytest.mark.parametrize("direction", [1, -1])
def test_trend_day_profits_in_trend_direction(direction):
    bars = pd.concat(
        [trend_day("2024-03-04", direction), trend_day("2024-03-05", direction)]
    )
    for cfg in (OrbConfig.orb15(), OrbConfig.orb30()):
        trades = run_orb(bars, cfg)
        assert list(trades.columns) == TRADE_COLUMNS
        assert len(trades) == 2
        assert (trades.direction == direction).all()
        assert (trades.exit_reason == "eod").all()
        assert (trades.net_pts > 0).all()
        t = trades.iloc[0]
        assert t.cost_pts == pytest.approx(0.314)
        assert t.net_pts == pytest.approx(t.gross_pts - 0.314)
        assert t.net_vnd == pytest.approx(t.net_pts * 100_000)
        assert t.exit_time == pd.Timestamp("2024-03-04 14:25")  # truoc ATC


def test_entry_is_next_bar_open_and_after_range():
    bars = trend_day("2024-03-04", 1)
    t = run_orb(bars, OrbConfig.orb15()).iloc[0]
    # nen 3 (09:15) la nen dau tien dong cua > high -> vao tai mo cua nen 09:20 (= dong nen 09:15)
    assert t.entry_time == pd.Timestamp("2024-03-04 09:20")
    assert t.entry_price == bars.loc["2024-03-04 09:20", "open"]


def test_stop_opposite_side_exits_next_open():
    closes = np.full(NB, 1800.0)
    closes[3:8] = [1801.5, 1802, 1802.5, 1803, 1803.5]
    closes[8:] = 1796.0  # dong cua duoi low cua khoang (1799.8) -> stop
    bars = make_day("2024-03-04", closes)
    t = run_orb(bars, OrbConfig.orb15()).iloc[0]
    assert t.direction == 1 and t.exit_reason == "stop"
    assert t.exit_time == pd.Timestamp(
        "2024-03-04 09:45"
    )  # nen 09:40 dong thung low, thoat mo cua 09:45
    assert t.exit_price == bars.loc["2024-03-04 09:45", "open"] == 1796.0
    assert t.gross_pts == pytest.approx(1796.0 - 1801.5)
    # stop giua khoang (mid) thoat som hon canh doi dien
    closes2 = closes.copy()
    closes2[5] = 1799.9  # quay lai duoi mid (1800) nhung chua thung low
    mid = run_orb(make_day("2024-03-04", closes2), OrbConfig(stop="mid")).iloc[0]
    opp = run_orb(make_day("2024-03-04", closes2), OrbConfig(stop="opposite")).iloc[0]
    assert mid.exit_reason == "stop" and mid.exit_time < opp.exit_time


def test_no_entry_after_cutoff_and_no_trade_without_breakout():
    flat = make_day("2024-03-04", np.full(NB, 1800.0))
    assert run_orb(flat).empty
    closes = np.full(NB, 1800.0)
    closes[LABELS.index("14:20")] = 1810.0  # vuot sau 14:15
    assert run_orb(make_day("2024-03-04", closes)).empty
    closes[LABELS.index("14:15")] = 1810.0  # bar 14:15 van duoc phep
    assert len(run_orb(make_day("2024-03-04", closes))) == 1


def test_incomplete_days_skipped_and_validation():
    bars = trend_day("2024-03-04", 1)
    assert run_orb(bars.iloc[1:]).empty  # thieu nen 09:00
    assert run_orb(bars.iloc[:4]).empty  # qua it nen
    with pytest.raises(ValueError):
        run_orb(bars.drop(columns="high"))
    with pytest.raises(TypeError):
        run_orb(bars.reset_index(drop=True))
    shuffled = bars.sample(frac=1.0, random_state=1)
    assert len(run_orb(shuffled)) == 1


def test_latency_delays_entry():
    bars = trend_day("2024-03-04", 1)
    t0 = run_orb(bars, OrbConfig()).iloc[0]
    t1 = run_orb(bars, OrbConfig(latency_bars=1)).iloc[0]
    assert t1.entry_time == t0.entry_time + pd.Timedelta(minutes=5)


def test_costs_follow_spec():
    bars = trend_day("2024-03-04", 1)
    spec = FuturesSpec("Z", fee_per_side_vnd=0.0, slippage_ticks=0.0)
    t = run_orb(bars, spec=spec).iloc[0]
    assert t.cost_pts == 0.0 and t.net_pts == t.gross_pts
    spec2 = FuturesSpec("Z", slippage_ticks=2.0)
    assert run_orb(bars, spec=spec2).iloc[0].cost_pts == pytest.approx(
        2 * (0.057 + 0.2)
    )


def test_random_walk_has_zero_gross_and_negative_net_after_costs():
    bars = random_walk_bars(2500, seed=5)
    trades = run_orb(bars, OrbConfig.orb15())
    assert len(trades) > 1500
    se = trades.gross_pts.std() / np.sqrt(len(trades))
    assert (
        abs(trades.gross_pts.mean()) < 3.5 * se
    )  # martingale: khong co edge truoc phi
    assert trades.net_pts.mean() < -0.1  # ky vong lo ~ chi phi 0.314 diem/lenh
    assert trades.net_pts.mean() == pytest.approx(trades.gross_pts.mean() - 0.314)
    assert (trades.net_pts.mean() + 3 * se) < 0


def test_seeded_trend_days_among_noise_make_profit():
    rng = np.random.default_rng(2)
    frames = []
    for i, d in enumerate(pd.bdate_range("2022-01-03", periods=200)):
        ds = d.strftime("%Y-%m-%d")
        if i % 4 == 0:
            frames.append(trend_day(ds, int(rng.choice([-1, 1]))))
        else:
            frames.append(make_day(ds, 1800 + np.cumsum(rng.normal(0, 0.4, NB))))
    trades = run_orb(pd.concat(frames))
    assert trades.net_pts.sum() > 0


@pytest.mark.parametrize(
    "cfg",
    [
        OrbConfig.orb15(),
        OrbConfig.orb30(),
        OrbConfig(stop="mid"),
        OrbConfig(latency_bars=1),
    ],
)
def test_no_lookahead(cfg):
    bars = random_walk_bars(60, seed=9, step=0.8)
    trades = run_orb(bars, cfg)
    assert len(trades) > 20
    rng = np.random.default_rng(1)
    for _, tr in trades.head(15).iterrows():
        day = bars[bars.index.normalize() == tr.date]
        pos = day.index.get_loc(tr.entry_time)
        # Pha huy toan bo du lieu SAU nen vao lenh (nen vao lenh chi duoc phep lo gia mo cua)
        corrupted = day.copy()
        junk = 1800 + rng.normal(0, 50, (len(day) - pos - 1, 4))
        corrupted.iloc[pos + 1 :, :] = np.sort(junk, axis=1)[
            :, [1, 3, 0, 2]
        ]  # open/high/low/close bat ky
        corrupted.iloc[pos, [1, 2, 3]] = [
            1e6,
            -1e6,
            1234.5,
        ]  # high/low/close nen vao lenh
        t2 = run_orb(corrupted, cfg)
        assert len(t2) == 1
        assert t2.iloc[0].direction == tr.direction
        assert t2.iloc[0].entry_time == tr.entry_time
        assert t2.iloc[0].entry_price == tr.entry_price
        # Cat bo du lieu sau nen vao lenh -> van vao lenh nhu cu
        truncated = day.iloc[: pos + 1]
        # (khong con nen cuoi de thoat nhung quyet dinh vao lenh khong doi)
        cut = _entry_only(truncated, cfg)
        assert cut is not None and cut == (tr.direction, tr.entry_time, tr.entry_price)


def _entry_only(day: pd.DataFrame, cfg: OrbConfig):
    """Chay ORB tren du lieu bi cat cuoi bang cach them 1 nen gia lap de co the thoat."""
    extra = day.iloc[[-1]].copy()
    extra.index = [day.index[-1] + pd.Timedelta(minutes=5)]
    padded = pd.concat([day, extra])
    t = run_orb(padded, cfg)
    if t.empty:
        return None
    r = t.iloc[0]
    return r.direction, r.entry_time, r.entry_price


def test_decision_only_changes_if_past_data_changes():
    bars = trend_day("2024-03-04", 1)
    altered = bars.copy()
    altered.loc["2024-03-04 09:10", "high"] += 5  # doi khoang mo cua -> doi tin hieu
    assert run_orb(altered).iloc[0].entry_time != run_orb(bars).iloc[0].entry_time


def test_daily_pnl():
    bars = pd.concat(
        [trend_day("2024-03-04", 1), make_day("2024-03-05", np.full(NB, 1800.0))]
    )
    trades = run_orb(bars)
    days = pd.DatetimeIndex(pd.to_datetime(["2024-03-04", "2024-03-05", "2024-03-06"]))
    s = daily_pnl(trades, days)
    assert s.iloc[0] == trades.net_pts.iloc[0] and s.iloc[1] == 0 and s.iloc[2] == 0
    assert (daily_pnl(trades.iloc[0:0], days) == 0).all()
    assert VN30F.multiplier == 100_000 and time(14, 25) == OrbConfig().exit_bar
