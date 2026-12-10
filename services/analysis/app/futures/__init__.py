"""Index futures analytics for VN30 and VN100 contracts (HNX).

Pure computation: callers pass prices fetched for one request; nothing here
stores market data.
"""

from .backtest import BacktestResult, Trade, run_backtest
from .contracts import CONTRACTS, VN30, VN100, ContractSpec, ExpiryCalendar
from .pricing import Basis, Dividend, TermPoint, TermStructure, basis, fair_value, implied_carry, term_structure
from .risk import CostModel, Sizing, SizingRule, size_position
from .signals import FuturesBar, Signal, TrendParams, adjusted_closes, atr, realized_vol, trend_signals

__all__ = [
    "BacktestResult", "Basis", "CONTRACTS", "ContractSpec", "CostModel", "Dividend", "ExpiryCalendar",
    "FuturesBar", "Signal", "Sizing", "SizingRule", "TermPoint", "TermStructure", "Trade", "TrendParams",
    "VN100", "VN30", "adjusted_closes", "atr", "basis", "fair_value", "implied_carry", "realized_vol",
    "run_backtest", "size_position", "term_structure", "trend_signals",
]
