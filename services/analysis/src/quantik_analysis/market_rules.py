"""Quy tắc thị trường chứng khoán Việt Nam.

Mọi hằng số dưới đây là hiểu biết của tác giả/spec nội bộ, CHƯA được kiểm chứng với
nguồn chính thức hiện hành (UNVERIFIED) — cần đối chiếu quy chế HOSE/HNX/UPCOM, thông tư
thanh toán và biểu phí công ty chứng khoán trước khi hiển thị cho khách:
- Biên độ ngày HOSE ±7%, HNX ±10%, UPCOM ±15% (VNMarketRules gốc, engines.py:12) - unverified.
- Bước giá HOSE: <10.000đ bước 10; 10.000-<50.000đ bước 50; >=50.000đ bước 100;
  HNX/UPCOM bước 100 - unverified.
- Lô giao dịch 100 cổ phiếu; thanh toán T+2 - unverified (đang có thảo luận thay đổi).
- Phí môi giới 0,15%/chiều (thực tế 0,1-0,3%); thuế bán 0,1% - unverified.
- Trượt giá theo hạng ADV20 (methodology-spec §0): >50 tỷ 0,1%; 10-50 tỷ 0,3%; 3-10 tỷ
  0,6%; <3 tỷ giả định 1,0% - các mức đều là giả định cần hiệu chuẩn (unverified).
"""

from __future__ import annotations

import math

BOARD_LOT = 100
SETTLEMENT_DAYS = 2
COMMISSION_BPS = 15.0  # mỗi chiều
SELL_TAX_BPS = 10.0
MIN_HOLD_SESSIONS = 2

PRICE_LIMIT_PCT = {"HOSE": 0.07, "HNX": 0.10, "UPCOM": 0.15}

# (ngưỡng ADV20 tối thiểu VND, hạng) giảm dần
LIQUIDITY_TIERS = ((50e9, "A"), (10e9, "B"), (3e9, "C"), (0.0, "D"))
SLIPPAGE_BPS = {"A": 10.0, "B": 30.0, "C": 60.0, "D": 100.0}


def _check_exchange(exchange: str) -> str:
    ex = exchange.upper()
    if ex not in PRICE_LIMIT_PCT:
        raise ValueError(f"Sàn không hỗ trợ: {exchange}")
    return ex


def price_limit_pct(exchange: str) -> float:
    return PRICE_LIMIT_PCT[_check_exchange(exchange)]


def tick_size(price: float, exchange: str) -> int:
    ex = _check_exchange(exchange)
    if ex != "HOSE":
        return 100
    if price < 10_000:
        return 10
    if price < 50_000:
        return 50
    return 100


def round_to_tick(price: float, exchange: str, mode: str = "nearest") -> float:
    """Làm tròn về bội số bước giá. mode: nearest | down | up."""
    tick = tick_size(price, exchange)
    q = price / tick
    if mode == "down":
        n = math.floor(q + 1e-9)
    elif mode == "up":
        n = math.ceil(q - 1e-9)
    elif mode == "nearest":
        n = math.floor(q + 0.5)
    else:
        raise ValueError(f"mode không hợp lệ: {mode}")
    return float(n * tick)


def limit_prices(ref_price: float, exchange: str) -> tuple[float, float]:
    """(giá sàn, giá trần) của phiên kế tiếp theo giá tham chiếu; trần làm tròn xuống, sàn lên."""
    lim = price_limit_pct(exchange)
    ceiling = round_to_tick(ref_price * (1 + lim), exchange, "down")
    floor = round_to_tick(ref_price * (1 - lim), exchange, "up")
    return floor, ceiling


def liquidity_tier(adv20_vnd: float) -> str:
    for threshold, tier in LIQUIDITY_TIERS:
        if adv20_vnd >= threshold:
            return tier
    return "D"


def slippage_bps(tier: str) -> float:
    return SLIPPAGE_BPS[tier]
