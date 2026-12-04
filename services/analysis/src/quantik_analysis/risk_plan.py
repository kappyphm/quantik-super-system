"""Kế hoạch rủi ro: ATR14, dừng lỗ/chốt lời theo bước giá & biên độ, sizing, ngày thoát."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from quantik_analysis.costs import roundtrip_bps
from quantik_analysis.market_rules import (
    BOARD_LOT,
    limit_prices,
    round_to_tick,
    tick_size,
)


def atr(df: pd.DataFrame, period: int = 14) -> float:
    prev = df["close"].shift(1)
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1
    ).max(axis=1)
    return float(tr.ewm(alpha=1 / period, adjust=False).mean().iloc[-1])


def stop_target(entry: float, atr_value: float, exchange: str, stop_mult: float = 2.0,
                target_mult: float = 3.0) -> dict:
    """Dừng lỗ làm tròn xuống, chốt lời làm tròn xuống; cả hai nằm trong biên độ phiên kế tiếp."""
    floor, ceiling = limit_prices(entry, exchange)
    flags = []
    raw_stop = entry - stop_mult * atr_value
    raw_target = entry + target_mult * atr_value
    stop = round_to_tick(max(raw_stop, floor), exchange, "down")
    stop = max(stop, floor)
    if raw_stop < floor:
        flags.append("STOP_CLAMPED_TO_FLOOR")
    target = round_to_tick(min(raw_target, ceiling), exchange, "down")
    if raw_target > ceiling:
        flags.append("TARGET_CLAMPED_TO_CEILING")
    if stop >= entry:
        stop = max(floor, entry - tick_size(entry, exchange))
        flags.append("STOP_MIN_ONE_TICK")
    if target <= entry:
        target = min(ceiling, entry + tick_size(entry, exchange))
        flags.append("TARGET_MIN_ONE_TICK")
    return {"entry": entry, "stop": stop, "target": target, "floor_price": floor,
            "ceiling_price": ceiling, "flags": flags}


def exit_days(shares: int, avg_volume: float, participation: float) -> int | None:
    cap = participation * avg_volume
    if cap <= 0:
        return None
    return max(1, math.ceil(shares / cap)) if shares > 0 else 0


def position_size(entry: float, stop: float, tier: str, avg_volume20: float, account: float,
                  risk_pct: float = 0.02, max_pos_pct: float = 0.15,
                  adv_participation: float = 0.05) -> dict:
    """Số cổ phiếu (bội 100) = min(rủi ro 2%, vị thế tối đa 15%, <=5% ADV20 theo cổ phiếu)."""
    risk_per_share = (entry - stop) + entry * roundtrip_bps(tier) / 1e4
    by_risk = account * risk_pct / risk_per_share if risk_per_share > 0 else 0.0
    by_pos = account * max_pos_pct / entry if entry > 0 else 0.0
    by_adv = adv_participation * avg_volume20
    caps = {"risk": by_risk, "position": by_pos, "adv": by_adv}
    binding = min(caps, key=lambda k: caps[k])
    shares = int(math.floor(min(caps.values()) / BOARD_LOT) * BOARD_LOT)
    uncapped = int(math.floor(min(by_risk, by_pos) / BOARD_LOT) * BOARD_LOT)
    return {"shares": max(shares, 0), "value_vnd": max(shares, 0) * entry,
            "binding_cap": binding, "risk_per_share": risk_per_share,
            "risk_amount_vnd": max(shares, 0) * risk_per_share,
            "shares_by_cap": {k: float(v) for k, v in caps.items()},
            "shares_without_adv_cap": max(uncapped, 0)}


def build_risk_plan(df: pd.DataFrame, exchange: str, tier: str, cfg) -> dict:
    entry = float(df["close"].iloc[-1])
    a = atr(df, cfg.atr_period)
    st = stop_target(entry, a, exchange, cfg.stop_atr_mult, cfg.target_atr_mult)
    avg_vol = float(df["volume"].tail(20).mean())
    size = position_size(entry, st["stop"], tier, avg_vol, cfg.account_size_vnd, cfg.risk_per_trade,
                         cfg.max_position_pct, cfg.max_adv_participation)
    risk = entry - st["stop"]
    rr = (st["target"] - entry) / risk if risk > 0 else float("nan")
    ed = exit_days(size["shares"], avg_vol, cfg.max_adv_participation)
    ed_unc = exit_days(size["shares_without_adv_cap"], avg_vol, cfg.max_adv_participation)
    return {"atr": a, "atr_pct": a / entry, **st, "reward_risk": None if np.isnan(rr) else rr,
            "sizing": size, "exit_days": ed, "exit_days_without_adv_cap": ed_unc,
            "account_size_vnd": cfg.account_size_vnd,
            "settlement": "T+2", "board_lot": BOARD_LOT}
