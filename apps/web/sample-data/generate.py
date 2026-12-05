"""Sinh dữ liệu mẫu cho apps/web bằng chính engine (screening, analysis, derivatives).

Dữ liệu đầu vào là tổng hợp (seed cố định), không phải giá thị trường thật. Ký hiệu mã chỉ dùng
làm nhãn; số liệu không phản ánh giá hay xếp hạng của doanh nghiệp thật.

Chạy:
    cd services/analysis && uv run --with-editable ../screening python ../../apps/web/sample-data/generate.py
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "services/screening/tests"))
sys.path.insert(0, str(REPO / "services/analysis/tests"))

import engine_synth  # noqa: E402
from synth import FakeSource  # noqa: E402

from quantik_analysis import analyze  # noqa: E402
from quantik_analysis.config import AnalysisConfig  # noqa: E402
from quantik_analysis.derivatives import futures as fut  # noqa: E402
from quantik_analysis.derivatives import rules as drules  # noqa: E402
from quantik_analysis.derivatives import volsurface as vs  # noqa: E402
from quantik_analysis.derivatives import warrants as wr  # noqa: E402
from quantik_analysis.derivatives.calendar import TradingCalendar  # noqa: E402
from quantik_analysis.derivatives.cw_screen import CwListing, ScreenContext, screen_cw  # noqa: E402
from quantik_screening.data import Listing  # noqa: E402
from quantik_screening.market_rules import Exchange  # noqa: E402
from quantik_screening.pipeline import Slot, run_screening  # noqa: E402

SESSION = dt.date(2026, 12, 4)
GENERATED_AT = dt.datetime(2026, 12, 4, 10, 30, tzinfo=dt.UTC)
SEED = 20261204

# (mã, sàn, ngành). Nhãn mã chỉ để hiển thị; số liệu là tổng hợp.
UNIVERSE: list[tuple[str, Exchange, str]] = [
    ("VCB", Exchange.HOSE, "Ngân hàng"), ("BID", Exchange.HOSE, "Ngân hàng"),
    ("CTG", Exchange.HOSE, "Ngân hàng"), ("TCB", Exchange.HOSE, "Ngân hàng"),
    ("MBB", Exchange.HOSE, "Ngân hàng"), ("ACB", Exchange.HOSE, "Ngân hàng"),
    ("VPB", Exchange.HOSE, "Ngân hàng"), ("STB", Exchange.HOSE, "Ngân hàng"),
    ("HDB", Exchange.HOSE, "Ngân hàng"), ("SHB", Exchange.HNX, "Ngân hàng"),
    ("VHM", Exchange.HOSE, "Bất động sản"), ("VIC", Exchange.HOSE, "Bất động sản"),
    ("NVL", Exchange.HOSE, "Bất động sản"), ("KDH", Exchange.HOSE, "Bất động sản"),
    ("DXG", Exchange.HOSE, "Bất động sản"), ("PDR", Exchange.HOSE, "Bất động sản"),
    ("DIG", Exchange.HOSE, "Bất động sản"), ("KBC", Exchange.HOSE, "Bất động sản"),
    ("IDC", Exchange.HNX, "Bất động sản"), ("SZC", Exchange.HOSE, "Bất động sản"),
    ("FPT", Exchange.HOSE, "Công nghệ"), ("CMG", Exchange.HOSE, "Công nghệ"),
    ("ELC", Exchange.HOSE, "Công nghệ"), ("CTR", Exchange.UPCOM, "Công nghệ"),
    ("VGI", Exchange.UPCOM, "Công nghệ"), ("FOX", Exchange.UPCOM, "Công nghệ"),
    ("VNM", Exchange.HOSE, "Thực phẩm"), ("MSN", Exchange.HOSE, "Thực phẩm"),
    ("SAB", Exchange.HOSE, "Thực phẩm"), ("DBC", Exchange.HOSE, "Thực phẩm"),
    ("PAN", Exchange.HOSE, "Thực phẩm"), ("QNS", Exchange.UPCOM, "Thực phẩm"),
    ("HPG", Exchange.HOSE, "Thép"), ("HSG", Exchange.HOSE, "Thép"),
    ("NKG", Exchange.HOSE, "Thép"), ("TLH", Exchange.HOSE, "Thép"),
    ("SMC", Exchange.HOSE, "Thép"), ("VGS", Exchange.HNX, "Thép"),
    ("SSI", Exchange.HOSE, "Chứng khoán"), ("VND", Exchange.HOSE, "Chứng khoán"),
    ("HCM", Exchange.HOSE, "Chứng khoán"), ("VCI", Exchange.HOSE, "Chứng khoán"),
    ("MBS", Exchange.HNX, "Chứng khoán"), ("SHS", Exchange.HNX, "Chứng khoán"),
    ("GAS", Exchange.HOSE, "Dầu khí"), ("PLX", Exchange.HOSE, "Dầu khí"),
    ("PVD", Exchange.HOSE, "Dầu khí"), ("PVS", Exchange.HNX, "Dầu khí"),
    ("BSR", Exchange.UPCOM, "Dầu khí"), ("OIL", Exchange.UPCOM, "Dầu khí"),
    ("MWG", Exchange.HOSE, "Bán lẻ"), ("PNJ", Exchange.HOSE, "Bán lẻ"),
    ("FRT", Exchange.HOSE, "Bán lẻ"), ("DGW", Exchange.HOSE, "Bán lẻ"),
    ("PET", Exchange.HOSE, "Bán lẻ"), ("MCH", Exchange.UPCOM, "Bán lẻ"),
    ("ACV", Exchange.UPCOM, "Dịch vụ"), ("BCM", Exchange.UPCOM, "Dịch vụ"),
]




def dump(name: str, obj: object) -> None:
    path = HERE / name
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n",
                    encoding="utf-8")
    print(f"{name}: {path.stat().st_size / 1024:.0f} KB")


# --------------------------------------------------------------------------- dữ liệu giá tổng hợp chung
TRENDING = ["FPT", "VCB", "HPG", "SSI", "GAS", "PNJ", "MSN", "ACB", "KBC", "DGW", "CTG", "VND"]
N_BARS = 900  # đủ dài cho analysis; screening tự cắt history_bars = 400
TREND_BARS = 420
# Giá đóng cửa cuối (VND) theo dải thật; mã không liệt kê lấy ngẫu nhiên theo seed trong dải của ngành.
TARGET_CLOSE = {
    "FPT": 118_500.0, "VCB": 92_300.0, "HPG": 27_400.0, "MWG": 64_800.0, "SSI": 31_200.0, "SHS": 17_600.0,
    "BID": 47_500.0, "CTG": 36_800.0, "TCB": 33_900.0, "MBB": 26_100.0, "ACB": 25_400.0, "VPB": 20_300.0,
    "STB": 42_700.0, "HDB": 27_900.0, "SHB": 13_800.0, "VHM": 41_900.0, "VIC": 96_000.0, "VNM": 61_500.0,
    "MSN": 71_200.0, "GAS": 76_800.0, "PLX": 38_900.0, "SAB": 54_600.0, "PNJ": 94_300.0, "VND": 21_800.0,
}
SECTOR_RANGE = {
    "Ngân hàng": (14_000, 50_000), "Bất động sản": (12_000, 60_000), "Công nghệ": (30_000, 110_000),
    "Thực phẩm": (15_000, 70_000), "Thép": (8_000, 30_000), "Chứng khoán": (15_000, 40_000),
    "Dầu khí": (12_000, 50_000), "Bán lẻ": (20_000, 90_000), "Dịch vụ": (15_000, 60_000),
}


def build_source(provisional: bool) -> FakeSource:
    """Một chuỗi OHLCV cho mỗi mã, dùng chung cho screening (AM/PM) và analysis."""
    from synth import bars_from_returns, calendar, stock_returns

    src = FakeSource(n_symbols=1, n_bars=N_BARS, seed=SEED % 10_000)  # chỉ lấy chỉ số thị trường
    m = np.diff(src.index["close"].to_numpy()) / src.index["close"].to_numpy()[:-1]
    m = np.concatenate([[0.0], m])
    idx = calendar(N_BARS)
    rng = np.random.default_rng(SEED)
    frames: dict[str, pd.DataFrame] = {}
    items: list[Listing] = []
    for i, (sym, exch, sector) in enumerate(UNIVERSE):
        idio = 0.010 + 0.015 * rng.random()
        ret = stock_returns(rng, m, 0.8 + 0.4 * rng.random(), idio)
        if sym in TRENDING:  # xu hướng tăng đều ở giai đoạn gần đây (có STRONG, nhãn Khỏe)
            drift = rng.uniform(0.0016, 0.0026)
            ret[-TREND_BARS:] = np.clip(drift + rng.normal(0, 0.008, TREND_BARS), -0.05, 0.05)
        lo, hi = SECTOR_RANGE[sector]
        target = TARGET_CLOSE.get(sym) or float(round(rng.uniform(lo, hi) / 100) * 100)
        p0 = target / float(np.prod(1.0 + ret))
        frames[sym] = bars_from_returns(rng, ret, price0=p0, base_volume=float(rng.uniform(700_000, 2_500_000)), idx=idx)
        items.append(Listing(sym, exch, sector))
    # Hai mã để minh hoạ lý do loại: lịch sử ngắn (cũng là mã analysis không đủ dữ liệu), thanh khoản mỏng.
    frames["ABC"] = bars_from_returns(rng, rng.normal(0, 0.01, 45), idx=calendar(45))
    items.append(Listing("ABC", Exchange.UPCOM, "Dịch vụ"))
    frames["XYZ"] = bars_from_returns(rng, rng.normal(0, 0.012, N_BARS), base_volume=1_500.0, idx=idx)
    items.append(Listing("XYZ", Exchange.HNX, "Dịch vụ"))
    if provisional:  # slot AM: phiên cuối chưa đủ, khối lượng một phần và giá tạm tính
        rng = np.random.default_rng(SEED + 1)
        for sym, df in frames.items():
            if len(df) < 100:
                continue
            df = df.copy()
            last = df.index[-1]
            prev_close = df["close"].iloc[-2]
            c = float(np.clip(df.loc[last, "close"] * (1 + rng.normal(0, 0.004)), prev_close * 0.95, prev_close * 1.05))
            df.loc[last, "close"] = c
            df.loc[last, "high"] = max(df.loc[last, "high"], c, df.loc[last, "open"])
            df.loc[last, "low"] = min(df.loc[last, "low"], c, df.loc[last, "open"])
            df.loc[last, "volume"] = df.loc[last, "volume"] * 0.45
            frames[sym] = df
    src.frames = frames
    src.items = items
    return src


# --------------------------------------------------------------------------- screening
def gen_screening() -> dict[str, dict]:
    out = {}
    for slot in (Slot.AM, Slot.PM):
        src = build_source(provisional=slot is Slot.AM)
        run = run_screening(src, SESSION, slot, run_id=f"run-{SESSION.isoformat()}-{slot.value}", now=GENERATED_AT)
        out[slot.value] = json.loads(run.to_json())
        dump(f"screening-{slot.value}.json", out[slot.value])
    return out


# --------------------------------------------------------------------------- analysis
ANALYSIS_SYMBOLS = [("FPT", "HOSE"), ("VCB", "HOSE"), ("HPG", "HOSE"), ("MWG", "HOSE"), ("SSI", "HOSE"),
                    ("SHS", "HNX"), ("ABC", "HOSE")]


def gen_analysis() -> dict:
    """Analysis dùng đúng chuỗi OHLCV của slot PM trong screening (cùng phiên, cùng giá)."""
    src = build_source(provisional=False)
    index = src.index
    reports: dict[str, dict] = {}
    for sym, exch in ANALYSIS_SYMBOLS:
        rep = analyze(sym, src.frames[sym], index, AnalysisConfig(exchange=exch, as_of=SESSION))
        reports[sym] = json.loads(rep.to_json())
        print(sym, rep.status, rep.to_dict()["action"]["label"])
    options = {
        "target_session": SESSION.isoformat(),
        "items": [{"symbol": s, "exchange": e, "eligible": True, "session": SESSION.isoformat()}
                  for s, e in ANALYSIS_SYMBOLS],
    }
    out = {"options": options, "reports": reports}
    dump("analysis.json", out)
    return out


# --------------------------------------------------------------------------- derivatives
def gen_derivatives() -> dict:
    cal = TradingCalendar.from_holidays([dt.date(2027, 1, 1)])
    spec = drules.VN30F
    costs = drules.ArbitrageCosts()
    spot = 1862.4
    carry_rate = 0.05
    exp1, exp2 = cal.next_expiry(SESSION), cal.next_expiry(SESSION, 1)
    t1, t2 = cal.year_fraction(SESSION, exp1), cal.year_fraction(SESSION, exp2)
    div2 = [(cal.year_fraction(SESSION, dt.date(2027, 1, 12)), 4.2)]  # điểm chỉ số, giả định
    dividends = {"VN30F1M": [], "VN30F2M": div2}
    t_by = {"VN30F1M": t1, "VN30F2M": t2}
    exp_by = {"VN30F1M": exp1, "VN30F2M": exp2}
    # Giá thị trường tổng hợp: F1M trong band, F2M vượt cận trên.
    fair1 = fut.theoretical_futures(spot, t1, carry_rate)
    fair2 = fut.theoretical_futures(spot, t2, carry_rate, div2)
    band2 = fut.fair_value_band(spot, t2, div2, costs, spec)
    prices = {"VN30F1M": round(fair1 + 0.9, 1), "VN30F2M": round(band2.upper + 1.3, 1)}
    refs = {"VN30F1M": round(prices["VN30F1M"] - 6.2, 1), "VN30F2M": round(prices["VN30F2M"] - 5.1, 1)}
    contracts = []
    for sym in ("VN30F1M", "VN30F2M"):
        t, f, dv = t_by[sym], prices[sym], dividends[sym]
        chk = fut.basis_band_check(f, spot, t, dv, costs, spec)
        ceil_, floor_ = fut.price_limits(refs[sym], spec)
        contracts.append({
            "symbol": sym,
            "expiry": exp_by[sym].isoformat(),
            "calendar_days": (exp_by[sym] - SESSION).days,
            "trading_days": cal.trading_days_between(SESSION, exp_by[sym]),
            "t_years": t,
            "price": f,
            "reference_price": refs[sym],
            "ceiling": ceil_,
            "floor": floor_,
            "spot": spot,
            "basis": fut.basis(f, spot),
            "theoretical_basis": fut.theoretical_basis(spot, t, carry_rate, dv),
            "fair_value": fut.theoretical_futures(spot, t, carry_rate, dv),
            "mispricing": fut.basis_mispricing(f, spot, t, carry_rate, dv),
            "implied_carry": fut.implied_carry(f, spot, t, dv),
            "band": {"lower": chk.band.lower, "upper": chk.band.upper, "width": chk.band.width,
                     "carry_fair": chk.band.carry_fair},
            "band_flag": chk.flag,
            "band_excess_points": chk.excess_points,
            "initial_margin_vnd": fut.initial_margin(f, 1.0, spec),
            "overnight_fee_vnd": fut.overnight_fee_vnd(1, 1.0, spec),
            "round_trip_cost_points": fut.round_trip_cost_points(spec),
        })
    spread_fair = fut.calendar_spread_fair(spot, t1, t2, carry_rate, div2)
    spread = {
        "near": "VN30F1M", "far": "VN30F2M",
        "market": prices["VN30F2M"] - prices["VN30F1M"],
        "fair": spread_fair,
        "mispricing": fut.calendar_spread_mispricing(prices["VN30F1M"], prices["VN30F2M"], spot, t1, t2,
                                                     carry_rate, div2),
    }
    futures_out = {
        "asof": SESSION.isoformat(),
        "contracts": contracts,
        "calendar_spread": spread,
        "spec": dataclasses.asdict(spec) | {"settlement": spec.settlement.value},
        "assumptions": {
            "spot": spot, "spot_label": "VN30 (điểm, dữ liệu tổng hợp)", "carry_rate": carry_rate,
            "borrow_rate": costs.borrow_rate, "deposit_rate": costs.deposit_rate,
            "dividends_points": [{"ex_date": "2027-01-12", "t_years": div2[0][0], "points": div2[0][1]}],
            "arbitrage_costs": dataclasses.asdict(costs),
            "notes": ["Mọi tham số thị trường là cấu hình chưa đối chiếu văn bản gốc.",
                      "Cận dưới của band chỉ là cận lý thuyết vì bán khống rổ cổ phiếu bị hạn chế."],
        },
    }

    # ---- CW: bảng screen và mặt cong SVI
    rate, div_yield = 0.045, 0.0
    und = {  # mã CKCS: (spot, vol cơ sở, seed)
        "FPT": (118_500.0, 0.30, 1), "HPG": (27_400.0, 0.36, 2),
        "MWG": (64_800.0, 0.34, 3), "VHM": (41_900.0, 0.38, 4),
    }
    rng = np.random.default_rng(SEED)

    def smile_vol(base: float, k: float, t: float) -> float:
        return base + 0.12 * k * k / max(t, 0.05) ** 0.5 - 0.10 * k

    listings: dict[str, list[CwListing]] = {u: [] for u in und}
    spec_rows: dict[str, dict] = {}
    expiries = [dt.date(2027, 2, 26), dt.date(2027, 4, 23), dt.date(2027, 6, 18)]
    plan: list[tuple[str, int, float, float]] = [  # (CKCS, kỳ hạn idx, strike/spot, ratio)
        ("FPT", 0, 0.95, 5), ("FPT", 1, 1.00, 5), ("FPT", 2, 1.08, 5), ("FPT", 1, 1.15, 5),
        ("HPG", 0, 1.00, 2), ("HPG", 2, 1.10, 2),
        ("MWG", 1, 0.98, 4), ("MWG", 2, 1.05, 4),
        ("VHM", 0, 1.00, 4), ("VHM", 1, 1.12, 4),
    ]
    for i, (u, ei, mny, ratio) in enumerate(plan, start=1):
        s0, base, _ = und[u]
        strike = round(s0 * mny / 100) * 100.0
        expiry = expiries[ei]
        t = cal.year_fraction(SESSION, expiry)
        k = math.log(strike / s0)
        w = wr.Warrant(strike, float(ratio), True)
        fix = wr.fixing_set(SESSION, expiry, cal)
        iv = smile_vol(base, k, t) * (1 + rng.normal(0, 0.03))
        px = wr.mm_price(w, s0, iv, rate, div_yield, t, fix)
        px = max(drules.floor_to_tick(px, 10.0), 10.0)
        code = f"C{u}{expiry:%y}{i:02d}"
        listings[u].append(CwListing(code, w, expiry, px))
        spec_rows[code] = {"underlying": u, "strike": strike, "ratio": ratio, "expiry": expiry.isoformat(),
                           "issuer": "Tổng hợp", "settlement": "CASH_AVG_5D"}
    rows_out = []
    for u, (s0, base, seed) in und.items():
        hist = np.clip(np.random.default_rng(SEED + seed).normal(base, 0.025, 250), 0.1, 0.8)
        ctx = ScreenContext(SESSION, s0, rate, div_yield, cal, list(hist), reference_vol=base)
        for row in screen_cw(listings[u], ctx):
            d = dataclasses.asdict(row)
            d |= spec_rows[row.symbol] | {"spot": s0}
            rows_out.append(d)
    rows_out.sort(key=lambda d: d["symbol"])

    # Mặt cong SVI cho FPT từ IV của lưới CW tổng hợp (3 kỳ hạn x 6 strike)
    s0, base, _ = und["FPT"]
    quotes, market_pts = [], []
    for ei, expiry in enumerate(expiries):
        t = cal.year_fraction(SESSION, expiry)
        fix = wr.fixing_set(SESSION, expiry, cal)
        for mny in (0.85, 0.92, 1.0, 1.08, 1.16, 1.25):
            strike = round(s0 * mny / 100) * 100.0
            w = wr.Warrant(strike, 5.0, True)
            k = math.log(strike / s0)
            px = max(drules.floor_to_tick(
                wr.mm_price(w, s0, smile_vol(base, k, t) * (1 + rng.normal(0, 0.015)), rate, div_yield, t, fix), 10.0), 10.0)
            try:
                iv = wr.implied_vol_warrant(px, w, s0, rate, div_yield, t, fix)
            except Exception:  # noqa: BLE001
                continue
            quotes.append(vs.VolQuote(strike, t, s0, iv))
            market_pts.append({"expiry": expiry.isoformat(), "t": t, "strike": strike, "k": k, "iv": iv})
    surface, skipped = vs.fit_surface(quotes)
    rep = surface.check()
    slices = []
    kgrid = np.linspace(-0.35, 0.35, 29)
    for sl in surface.slices:
        slices.append({
            "t": sl.t,
            "expiry": min(expiries, key=lambda e: abs(cal.year_fraction(SESSION, e) - sl.t)).isoformat(),
            "params": dataclasses.asdict(sl.params),
            "rmse_vol": sl.rmse_vol, "n_points": sl.n_points, "butterfly_free": sl.butterfly_free,
            "curve": [{"k": float(k), "iv": float(v)} for k, v in zip(kgrid, sl.implied_vol(kgrid), strict=True)],
        })
    smile = {
        "underlying": "FPT", "spot": s0, "model": "SVI",
        "slices": slices, "market_points": market_pts,
        "skipped_maturities": skipped,
        "arbitrage_free": rep.arbitrage_free,
        "butterfly_min_g": {f"{k:.6f}": v for k, v in rep.butterfly_min_g.items()},
        "calendar_violations": len(rep.calendar_violations),
        "assumptions": {"rate": rate, "div_yield": div_yield,
                        "notes": ["Vol từ mặt cong dùng như hằng số (sticky-strike) cho Greeks.",
                                  "Mặt cong fit bằng bình phương tối thiểu có phạt."]},
    }
    out = {"futures": futures_out,
           "cw_screen": {"asof": SESSION.isoformat(), "rows": rows_out,
                         "assumptions": {"rate": rate, "div_yield": div_yield,
                                         "reference_vol_note": "Vol tham chiếu cấu hình theo từng CKCS; percentile so với mẫu vol tổng hợp 250 điểm.",
                                         "model": "moment matching, bình quân 5 phiên CKCS"}},
           "smile": smile}
    dump("derivatives.json", out)
    return out


# --------------------------------------------------------------------------- plans
def gen_plans() -> dict:
    """Gói production (nguồn: quantik---design docs/LAUNCH-OFFER-PRODUCTION.md, 2026-10-19).

    Pro: 149.000 đ/30 ngày, 20 lượt/ngày, 1 yêu cầu đồng thời, id 62f64ccf-...; giá niêm yết 229.000 đ.
    Free: cấp một lần khi đăng ký, 30 ngày, 5 lượt/ngày, 1 yêu cầu đồng thời. Giá/quota theo
    contracts.ts (Plan). Id gói Free không có trong tài liệu nên dùng khoá cố định "free".
    """
    plans = [
        {"plan_id": "free", "name": "Free", "price_vnd": 0, "list_price_vnd": None, "duration_days": 30,
         "analysis_quota": 5, "daily_request_limit": 5, "active_limit": 1, "screening_quota": None,
         "currency": "VND", "available": False, "purchasable": False, "features": {}},
        {"plan_id": "62f64ccf-6ef4-47b7-9627-0b7f1acc9dee", "name": "QuanTik Pro", "price_vnd": 149_000,
         "list_price_vnd": 229_000, "duration_days": 30, "analysis_quota": 20, "daily_request_limit": 20,
         "active_limit": 1, "screening_quota": None, "currency": "VND", "available": True,
         "purchasable": True, "features": {}},
    ]
    out = {"source": "quantik---design/docs/LAUNCH-OFFER-PRODUCTION.md; frontend/src/lib/api/contracts.ts",
           "plans": plans}
    dump("plans.json", out)
    return out


def main() -> None:
    gen_plans()
    scr = gen_screening()
    gen_analysis()
    gen_derivatives()
    dump("manifest.json", {
        "synthetic": True, "seed": SEED, "session": SESSION.isoformat(),
        "generated_at": GENERATED_AT.isoformat(),
        "screening_runs": {k: v["run_id"] for k, v in scr.items()},
    })


if __name__ == "__main__":
    main()
