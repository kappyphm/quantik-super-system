"""Chi phí giao dịch khứ hồi và lợi nhuận ròng (đơn vị bps / phân số)."""

from __future__ import annotations

from quantik_analysis.market_rules import COMMISSION_BPS, SELL_TAX_BPS, slippage_bps


def roundtrip_bps(tier: str) -> float:
    return 2 * COMMISSION_BPS + SELL_TAX_BPS + 2 * slippage_bps(tier)


def net_return(gross_return: float, tier: str) -> float:
    """Lợi nhuận ròng (phân số) sau chi phí khứ hồi."""
    return gross_return - roundtrip_bps(tier) / 1e4


def cost_report(tier: str) -> dict:
    return {
        "tier": tier,
        "commission_bps_per_side": COMMISSION_BPS,
        "sell_tax_bps": SELL_TAX_BPS,
        "slippage_bps_per_side": slippage_bps(tier),
        "roundtrip_bps": roundtrip_bps(tier),
        "breakeven_gross_return": roundtrip_bps(tier) / 1e4,
        "verified": False,
    }
