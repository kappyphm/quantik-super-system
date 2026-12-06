"""Scoring engine tests on synthetic bars. No network."""
from datetime import date, timedelta

from app.scoring import (
    FALSE,
    TRUE,
    UNAVAILABLE,
    assess,
    compute_features,
    rank_results,
    score_symbol,
)

START = date(2026, 1, 1)


def make_bars(closes, volumes=None, opens=None, highs=None, lows=None):
    """Synthetic bars in VND (provider contract). Inputs are thousand-VND
    shorthand (20.0 = 20,000 VND) scaled x1000 here."""
    bars = []
    for i, close in enumerate(closes):
        open_ = opens[i] if opens else (closes[i - 1] if i else close)
        high = highs[i] if highs else max(open_, close) * 1.002 + 0.01
        low = lows[i] if lows else min(open_, close) * 0.998 - 0.01
        volume = volumes[i] if volumes else 200_000
        bars.append(
            {
                "date": (START + timedelta(days=i)).isoformat(),
                "open": float(open_) * 1000,
                "high": float(high) * 1000,
                "low": float(low) * 1000,
                "close": float(close) * 1000,
                "volume": float(volume),
            }
        )
    return bars


def flat_index(n, level=1000.0):
    return make_bars([level] * n, volumes=[10_000_000] * n)


def uptrend_bars(n=60):
    closes = [100 + i * 0.8 for i in range(n)]
    volumes = [150_000] * n
    volumes[-1] = 400_000  # vol spike on last session
    highs = [max(closes[i - 1] if i else closes[i], closes[i]) * 1.002 + 0.01 for i in range(n)]
    highs[-1] = closes[-1]  # close at the 20-session high -> S5 breakout
    return make_bars(closes, volumes=volumes, highs=highs)


def test_features_basic():
    bars = make_bars([100, 101, 102, 103, 104], volumes=[100, 100, 100, 100, 200])
    f = compute_features(bars)
    assert f["ma5"] == 102000.0  # VND (fixtures scale thousand-VND shorthand x1000)
    assert abs(f["pct_change_1d"] - (104 / 103 - 1)) < 1e-12
    assert f["sessions"] == 5


def test_strong_uptrend():
    bars = uptrend_bars(60)
    result = score_symbol("AAA", bars, flat_index(60))
    c = result["criteria"]
    assert c["S1"]["state"] == TRUE  # RS 1d > 0 vs flat index
    assert c["S2"]["state"] == TRUE  # vol spike
    assert c["S3"]["state"] == TRUE  # near high20
    assert c["S5"]["state"] == TRUE  # breakout: close >= high20
    assert c["S7"]["state"] == TRUE  # RS 10d > 0
    assert result["groups"]["strong"]["score"] >= 57
    assert result["hard_pass"] is True
    assert result["ranking_eligible"] is True
    assert result["overall_score"] == max(
        result["groups"]["strong"]["score"], result["groups"]["accumulation"]["score"]
    )
    assert result["assessment"] in ("STRONG", "LEAN_STRONG")


def test_accumulation_tight_range_declining_volume():
    closes = [100 + (0.3 if i % 2 else -0.3) for i in range(50)]
    volumes = [300_000 - i * 3_000 for i in range(50)]
    bars = make_bars(closes, volumes=volumes)
    result = score_symbol("BBB", bars, flat_index(50))
    c = result["criteria"]
    assert c["A1"]["state"] == TRUE  # tight range
    assert c["A2"]["state"] == TRUE  # vol declining
    assert c["A5"]["state"] == TRUE  # near resistance
    assert c["A6"]["state"] == TRUE  # long accumulation


def test_absorption_and_spring():
    n = 45
    closes = [100.0] * n
    volumes = [200_000] * n
    volumes[-5] = 800_000  # absorption session: vol_ratio >= 2, pct1 = 0 > -2%
    lows = [99.0] * n
    opens = [100.0] * n
    closes[-3] = 100.5
    lows[-3] = 90.0  # spring: low < prior low20, close > open
    bars = make_bars(closes, volumes=volumes, opens=opens, lows=lows)
    result = score_symbol("CCC", bars, flat_index(n))
    assert result["criteria"]["A3"]["state"] == TRUE
    assert result["criteria"]["A7"]["state"] == TRUE


def test_distribution_signals():
    n = 40
    closes = [120 - i * 0.5 for i in range(n)]  # steady decline
    volumes = [200_000] * n
    volumes[-1] = 500_000
    opens = list(closes)
    opens[-1] = closes[-2]
    closes[-1] = closes[-2]  # flat close on spike volume -> D1
    highs = [max(o, c) * 1.002 + 0.01 for o, c in zip(opens, closes)]
    highs[-1] = closes[-1] * 1.10  # long upper shadow -> D2
    bars = make_bars(closes, volumes=volumes, opens=opens, highs=highs)
    result = score_symbol("DDD", bars, flat_index(n))
    c = result["criteria"]
    assert c["D1"]["state"] == TRUE
    assert c["D2"]["state"] == TRUE
    assert c["D5"]["state"] == TRUE  # below MA20
    assert c["D6"]["state"] == TRUE  # dropped >=5% from high20


def test_failed_breakout_and_multi_distribution():
    n = 35
    closes = [100.0] * n
    highs = [101.0] * n
    highs[-4] = 110.0  # pokes above prior high20 but closes at 100 -> D3
    volumes = [200_000] * n
    for j in (-2, -5, -8):  # 3 distribution sessions in last 10 -> D7
        volumes[j] = 600_000
    bars = make_bars(closes, volumes=volumes, highs=highs)
    result = score_symbol("EEE", bars, flat_index(n))
    assert result["criteria"]["D3"]["state"] == TRUE
    assert result["criteria"]["D7"]["state"] == TRUE


def test_hh_hl_structure():
    n = 25
    closes = [100.0] * n
    highs = [100.0] * n
    lows = [99.0] * n
    # rising local peaks and troughs (order-2 extrema)
    for idx, peak in ((5, 105.0), (12, 108.0), (19, 112.0)):
        highs[idx] = peak
    for idx, trough in ((8, 95.0), (15, 97.0), (22, 98.0)):
        lows[idx] = trough
    bars = make_bars(closes, highs=highs, lows=lows)
    result = score_symbol("FFF", bars, flat_index(n))
    assert result["criteria"]["S6"]["state"] == TRUE


def test_tristate_insufficient_history():
    bars = make_bars([100 + i for i in range(10)])
    result = score_symbol("GGG", bars, flat_index(10))
    c = result["criteria"]
    for rule in ("S6", "A3", "A6", "A7", "D3", "D7"):
        assert c[rule]["state"] == UNAVAILABLE, rule
        assert c[rule]["reason"] == "INSUFFICIENT_HISTORY", rule
    assert result["ranking_eligible"] is False


def test_tristate_no_index():
    bars = uptrend_bars(60)
    result = score_symbol("HHH", bars, None)
    assert result["criteria"]["S1"]["state"] == UNAVAILABLE
    assert result["criteria"]["S1"]["reason"] == "INPUT_UNAVAILABLE"
    assert result["criteria"]["S7"]["state"] == UNAVAILABLE
    assert result["ranking_eligible"] is False


def test_invalid_bars():
    bars = make_bars([100, 101, 102])
    bars[1]["high"] = 50.0  # high below close -> invalid
    result = score_symbol("III", bars, None)
    assert all(c["state"] == UNAVAILABLE for c in result["criteria"].values())
    assert all(c["reason"] == "INVALID_OR_MISSING_BARS" for c in result["criteria"].values())
    assert result["hard_pass"] is False


def test_hard_pass_low_liquidity():
    # ~115 thousand VND x 5,000 shares ~ 0.6 billion VND per session < 1 billion
    bars = make_bars([100 + i * 0.5 for i in range(60)], volumes=[5_000] * 60)
    result = score_symbol("JJJ", bars, flat_index(60))
    assert result["hard_pass"] is False
    assert result["ranking_eligible"] is False
    assert "SCREENING_LOW_LIQUIDITY" in result["rejection_reasons"]


def test_assessment_thresholds():
    assert assess(57, 0, 42) == "STRONG"
    assert assess(57, 0, 43) == "LEAN_STRONG"  # distribution not < 43
    assert assess(0, 57, 0) == "ACCUMULATION"
    assert assess(0, 0, 57) == "DISTRIBUTION"
    assert assess(43, 0, 0) == "LEAN_STRONG"
    assert assess(0, 43, 0) == "LEAN_ACCUM"
    assert assess(42, 42, 42) == "NEUTRAL"
    # 4/7 and 3/7 as produced by group scores
    assert assess(4 / 7 * 100, 0, 2 / 7 * 100) == "STRONG"


def test_ranking_orders_and_excludes_ineligible():
    strong = score_symbol("AAA", uptrend_bars(60), flat_index(60))
    flat = score_symbol("BBB", make_bars([100.0] * 60), flat_index(60))
    short = score_symbol("CCC", make_bars([100 + i for i in range(10)]), flat_index(10))
    ranked = rank_results([flat, short, strong], top_n=70)
    overall_symbols = [r["symbol"] for r in ranked["overall"]]
    assert overall_symbols[0] == "AAA"
    assert "CCC" not in overall_symbols  # unavailable criteria -> ineligible
    assert ranked["overall"][0]["rank_overall"] == 1
    # top_n truncation
    ranked1 = rank_results([strong, flat], top_n=1)
    assert len(ranked1["overall"]) == 1


def test_group_score_math():
    result = score_symbol("KKK", uptrend_bars(60), flat_index(60))
    for group in ("strong", "accumulation", "distribution"):
        g = result["groups"][group]
        assert g["true_count"] + g["false_count"] + g["unavailable_count"] == 7
        assert abs(g["score"] - g["true_count"] / 7 * 100) < 1e-9
        assert g["coverage_ratio"] == (g["true_count"] + g["false_count"]) / 7
