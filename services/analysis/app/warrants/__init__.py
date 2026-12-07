"""Covered warrant (chứng quyền có bảo đảm) pricing for HOSE: European calls, cash settled
on the five-session average close of the underlying.

Pure computation: callers pass prices fetched for one request; nothing here
stores market data.
"""

from .pricing import (
    BSGreeks, Fixing, Greeks, ImpliedVol, MarketMetrics, WarrantModel, bs_call, bs_greeks, greeks,
    historical_vol, implied_vol, market_metrics, monte_carlo_price,
)
from .terms import (
    CorporateAction, WarrantTerms, adjust_fixings, adjust_terms, adjusted_reference, adjustment_factor,
    cash_settlement, infer_last_trading_date, parse_ratio, settlement_price, settlement_window,
)

__all__ = [
    "BSGreeks", "CorporateAction", "Fixing", "Greeks", "ImpliedVol", "MarketMetrics", "WarrantModel",
    "WarrantTerms", "adjust_fixings", "adjust_terms", "adjusted_reference", "adjustment_factor", "bs_call",
    "bs_greeks", "cash_settlement", "greeks", "historical_vol", "implied_vol", "infer_last_trading_date",
    "market_metrics", "monte_carlo_price", "parse_ratio", "settlement_price", "settlement_window",
]
