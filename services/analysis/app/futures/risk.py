"""Margin, costs and position size for index futures.

Rates that change by regulation (initial margin, fees, tax) are inputs with
defaults; check them against the current VSDC, HNX and Ministry of Finance
notices before relying on a result.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import floor

from .contracts import ContractSpec


@dataclass(frozen=True)
class CostModel:
    initial_margin_rate: float = 0.17  # VSDC initial margin as a fraction of notional
    exchange_fee_vnd: float = 2_700.0  # HNX, per contract per side
    clearing_fee_vnd: float = 0.0  # VSDC trade fee per contract per side, if any
    broker_fee_vnd: float = 0.0  # varies by broker
    position_fee_vnd: float = 2_550.0  # VSDC, per contract held overnight
    tax_rate: float = 0.001  # on the transfer value, every sale and purchase
    slippage_ticks: float = 1.0  # per side

    def __post_init__(self) -> None:
        if not 0 < self.initial_margin_rate < 1:
            raise ValueError("initial margin rate must be within (0, 1)")
        if min(self.exchange_fee_vnd, self.clearing_fee_vnd, self.broker_fee_vnd,
               self.position_fee_vnd, self.tax_rate, self.slippage_ticks) < 0:
            raise ValueError("costs must be nonnegative")

    def margin_vnd(self, spec: ContractSpec, price: float, contracts: int = 1) -> float:
        return spec.notional_vnd(price, abs(contracts)) * self.initial_margin_rate

    def transfer_value_vnd(self, spec: ContractSpec, price: float, contracts: int = 1) -> float:
        """Taxable transfer value: notional x initial margin rate / 2."""
        return self.margin_vnd(spec, price, contracts) / 2

    def side_cost_vnd(self, spec: ContractSpec, price: float, contracts: int) -> float:
        """Fees, tax and slippage of buying or selling ``contracts`` once."""
        n = abs(contracts)
        fees = n * (self.exchange_fee_vnd + self.clearing_fee_vnd + self.broker_fee_vnd)
        tax = self.tax_rate * self.transfer_value_vnd(spec, price, n)
        slippage = n * self.slippage_ticks * spec.tick_points * spec.multiplier_vnd
        return fees + tax + slippage


@dataclass(frozen=True)
class SizingRule:
    risk_per_trade: float = 0.01  # equity fraction lost if the stop is hit
    stop_atr: float = 2.0  # stop distance in ATRs
    max_margin_use: float = 0.5  # equity fraction allowed as initial margin
    max_contracts: int = 500  # HNX limit per order

    def __post_init__(self) -> None:
        if not 0 < self.risk_per_trade < 1 or self.stop_atr <= 0 or not 0 < self.max_margin_use <= 1:
            raise ValueError("invalid sizing rule")


@dataclass(frozen=True)
class Sizing:
    contracts: int
    by_risk: int
    by_margin: int
    stop_points: float
    margin_vnd: float
    leverage: float  # notional / equity
    loss_pct_margin_per_1pct_move: float


def size_position(
    equity_vnd: float, price: float, atr_points: float, spec: ContractSpec,
    costs: CostModel = CostModel(), rule: SizingRule = SizingRule(),
) -> Sizing:
    """Contracts for one trade: the smaller of the risk budget and the margin budget."""
    if equity_vnd <= 0 or price <= 0 or atr_points <= 0:
        return Sizing(0, 0, 0, 0.0, 0.0, 0.0, 0.0)
    stop = rule.stop_atr * atr_points
    by_risk = floor(equity_vnd * rule.risk_per_trade / (stop * spec.multiplier_vnd))
    by_margin = floor(equity_vnd * rule.max_margin_use / costs.margin_vnd(spec, price))
    n = max(0, min(by_risk, by_margin, rule.max_contracts))
    return Sizing(
        contracts=n,
        by_risk=by_risk,
        by_margin=by_margin,
        stop_points=stop,
        margin_vnd=costs.margin_vnd(spec, price, n),
        leverage=spec.notional_vnd(price, n) / equity_vnd,
        loss_pct_margin_per_1pct_move=0.01 / costs.initial_margin_rate,
    )
