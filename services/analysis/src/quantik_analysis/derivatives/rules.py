"""Luat thi truong dang cau hinh.

TAT CA gia tri duoi day deu "unverified": chua doi chieu voi van ban goc
(HNX/VSDC/UBCKNN/HOSE). Khong viet cung trong cong thuc; moi ham nhan spec.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class SettlementMethod(StrEnum):
    """Cach tinh gia thanh toan cuoi cung hop dong tuong lai."""

    CLOSE = "CLOSE"
    AVG_LAST_30M = "AVG_LAST_30M"


@dataclass(frozen=True)
class CalendarRules:
    """Quy tac ngay dao han. unverified (nguon: thong bao HNX ve hop dong tuong lai)."""

    expiry_weekday: int = 3  # Monday=0 ... Thursday=3. unverified
    expiry_nth: int = 3  # thu Nam thu 3 trong thang. unverified
    # Khi ngay dao han roi vao ngay nghi: "previous" = ngay giao dich lien truoc. unverified
    holiday_shift: Literal["previous", "next"] = "previous"
    year_basis: int = 365  # ACT/365


@dataclass(frozen=True)
class FuturesSpec:
    """Dac ta hop dong tuong lai chi so. Moi truong deu unverified."""

    symbol: str
    multiplier: float = 100_000.0  # VND/diem. unverified
    tick: float = 0.1  # diem. unverified
    price_limit_pct: float = 0.07  # bien do +-7%. unverified
    # Ky quy ban dau: nguon mau thuan 13% hoac 17%; mac dinh 17% (bao thu). unverified
    initial_margin_rate: float = 0.17
    # Gia thanh toan cuoi: nguon moi hon = binh quan 30 phut cuoi. unverified
    settlement: SettlementMethod = SettlementMethod.AVG_LAST_30M
    settlement_window_minutes: int = 30  # unverified
    fee_per_side_vnd: float = (
        5_700.0  # moi gioi 3.000 + san 2.700 /hop dong/chieu. unverified
    )
    vsdc_fee_per_night_vnd: float = 2_550.0  # phi VSDC / hop dong / dem giu. unverified
    slippage_ticks: float = 1.0  # quy uoc backtest: 1 tick moi chieu
    roll_after_expiry_trading_days: int = 1  # cuon vao phien ke sau dao han. unverified

    @property
    def fee_points_per_side(self) -> float:
        return self.fee_per_side_vnd / self.multiplier

    @property
    def cost_points_per_side(self) -> float:
        """Phi + truot gia moi chieu, tinh bang diem."""
        return self.fee_points_per_side + self.slippage_ticks * self.tick


VN30F = FuturesSpec(symbol="VN30F")
# VN100F: "tuong tu" VN30F theo yeu cau; moi thong so unverified.
VN100F = FuturesSpec(symbol="VN100F")


@dataclass(frozen=True)
class WarrantSpec:
    """Quy dinh chung quyen co bao dam (CW). unverified."""

    tick: float = 10.0  # VND
    min_floor: float = 10.0  # gia san toi thieu VND
    settlement_days: int = 5  # binh quan gia dong cua CKCS 5 phien lien truoc dao han
    european: bool = True
    cash_settled: bool = True


CW_SPEC = WarrantSpec()


def _clean(x: float) -> float:
    return round(x, 10)


def floor_to_tick(x: float, tick: float) -> float:
    """Lam tron xuong boi so cua tick (co dung sai so thuc)."""
    return _clean(math.floor(x / tick + 1e-9) * tick)


def ceil_to_tick(x: float, tick: float) -> float:
    """Lam tron len boi so cua tick (co dung sai so thuc)."""
    return _clean(math.ceil(x / tick - 1e-9) * tick)


def futures_price_limits(
    reference: float, spec: FuturesSpec = VN30F
) -> tuple[float, float]:
    """(tran, san) hop dong tuong lai; tran lam tron xuong, san lam tron len (trong bien)."""
    ceiling = floor_to_tick(reference * (1.0 + spec.price_limit_pct), spec.tick)
    floor = ceil_to_tick(reference * (1.0 - spec.price_limit_pct), spec.tick)
    return ceiling, floor


def cw_price_limits(
    cw_reference: float,
    underlying_reference: float,
    underlying_ceiling: float,
    underlying_floor: float,
    ratio: float,
    spec: WarrantSpec = CW_SPEC,
) -> tuple[float, float]:
    """Tran/san CW = tham chieu CW +- (bien do CKCS)/n.

    Tran lam tron xuong theo tick, san lam tron len theo tick, san toi thieu ``spec.min_floor``.
    """
    if ratio <= 0:
        raise ValueError("ratio phai duong")
    if not underlying_floor <= underlying_reference <= underlying_ceiling:
        raise ValueError("can: san <= tham chieu <= tran cua CKCS")
    up = (underlying_ceiling - underlying_reference) / ratio
    down = (underlying_reference - underlying_floor) / ratio
    ceiling = floor_to_tick(cw_reference + up, spec.tick)
    floor = ceil_to_tick(cw_reference - down, spec.tick)
    return ceiling, max(floor, spec.min_floor)


@dataclass(frozen=True)
class ArbitrageCosts:
    """Chi phi arbitrage co so (ro co phieu <-> hop dong tuong lai). Moi truong deu unverified."""

    stock_fee_rate: float = (
        0.0015  # phi moi gioi co phieu moi chieu (ty le gia tri). unverified
    )
    stock_sale_tax_rate: float = 0.001  # thue ban chung khoan 0,1%. unverified
    stock_slippage_rate: float = 0.0005  # truot gia ro nhieu ma (ty le). unverified
    stock_borrow_fee_rate: float = (
        0.0  # phi vay co phieu de ban khong (nam). unverified
    )
    # Ban khong ro co phieu tai VN thuc te rat han che: can duoi chi la can ly thuyet.
    borrow_rate: float = 0.08  # lai vay (nam) de mua ro. unverified
    deposit_rate: float = 0.04  # lai gui (nam) khi ban ro. unverified

    @property
    def buy_cost_rate(self) -> float:
        return self.stock_fee_rate + self.stock_slippage_rate

    @property
    def sell_cost_rate(self) -> float:
        return self.stock_fee_rate + self.stock_slippage_rate + self.stock_sale_tax_rate
