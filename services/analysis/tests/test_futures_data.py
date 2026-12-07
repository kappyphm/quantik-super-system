"""Provider rows to labelled futures bars (daily and intraday); no network."""
from datetime import UTC, date, datetime

import pandas as pd
import pytest

from app.futures import ExpiryCalendar
from app.futures import data as d
from app.futures.intraday import ICT

CAL = ExpiryCalendar()


class Frame:
    def __init__(self, rows, unit="point"):
        self.rows, self.attrs = rows, {"price_unit": unit}

    def to_dict(self, orient):
        assert orient == "records"
        return list(self.rows)


def row(day, close, **extra):
    return {"time": f"{day}T00:00:00", "open": close, "high": close + 2, "low": close - 2, "close": close,
            "volume": 1000, **extra}


def test_bars_are_labelled_with_the_front_contract_and_roll_after_expiry():
    frame = Frame([row("2026-12-18", 1360.0), row("2026-12-16", 1350.0), row("2026-12-17", 1355.0)])
    bars = d.to_futures_bars(frame, "VN30", CAL)
    assert [b.session for b in bars] == [date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 18)]
    assert [b.contract for b in bars] == ["41I1-2026-12", "41I1-2026-12", "41I1-2027-01"]
    assert d.contract_label("VN100", date(2026, 12, 18), CAL) == "41I2-2027-01"


def test_invalid_rows_are_dropped_and_duplicates_keep_the_last():
    frame = Frame([row("2026-12-16", 1350.0), {"time": "2026-12-15", "open": None}, row("2026-12-16", 1351.0),
                   {"close": 1}])
    bars = d.to_futures_bars(frame, "VN30", CAL)
    assert len(bars) == 1 and bars[0].close == 1351.0


def test_unexpected_price_unit_is_rejected():
    with pytest.raises(d.FuturesDataError) as err:
        d.to_futures_bars(Frame([row("2026-12-16", 1.35)], unit="thousand_vnd"), "VN30", CAL)
    assert err.value.code == "UNEXPECTED_PRICE_UNIT"


def test_index_closes():
    assert d.to_index_closes(Frame([row("2026-12-16", 1348.5)])) == {date(2026, 12, 16): 1348.5}


def test_missing_dnse_credentials_have_their_own_code():
    def boom():
        raise RuntimeError("Chưa có khoá: DNSE_API_KEY (code=VNSTOCK_CREDENTIAL_MISSING, source=dnse)")
    with pytest.raises(d.FuturesDataError) as err:
        d._call(boom)
    assert err.value.code == "DNSE_CREDENTIAL_MISSING"


# --- intraday ---


def bar(when, close=1350.0, **extra):
    return {"time": when, "open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 10, **extra}


def test_intraday_time_formats_all_land_on_vietnam_clock():
    frame = Frame([
        bar(pd.Timestamp("2026-12-16 09:00", tz="Asia/Ho_Chi_Minh")),
        bar(datetime(2026, 12, 16, 9, 5, tzinfo=ICT)),
        bar("2026-12-16T09:10:00"),  # naive ISO: Vietnam time
        bar("2026-12-16T02:15:00Z"),  # UTC
        bar("2026-12-16T09:20:00+07:00"),
        bar(int(datetime(2026, 12, 16, 2, 25, tzinfo=UTC).timestamp())),  # epoch seconds
        bar(int(datetime(2026, 12, 16, 2, 30, tzinfo=UTC).timestamp()) * 1000),  # epoch ms
        bar(pd.Timestamp("2026-12-16 09:35")),  # naive Timestamp: Vietnam time
    ])
    bars = d.to_intraday_bars(frame, "VN30", CAL)
    assert [b.label for b in bars] == ["09:00", "09:05", "09:10", "09:15", "09:20", "09:25", "09:30", "09:35"]
    assert all(b.start.tzinfo is not None and b.session == date(2026, 12, 16) for b in bars)


def test_intraday_keeps_only_continuous_sessions():
    times = ["08:45", "09:00", "11:25", "11:30", "12:55", "13:00", "14:25", "14:30", "14:45"]
    frame = Frame([bar(f"2026-12-16T{t}:00+07:00") for t in times])
    assert [b.label for b in d.to_intraday_bars(frame, "VN30", CAL)] == ["09:00", "11:25", "13:00", "14:25"]


def test_intraday_drops_invalid_rows_dedupes_keeping_last_and_sorts():
    frame = Frame([
        bar("2026-12-16T09:10:00+07:00", 1352.0),
        bar("2026-12-16T09:00:00+07:00", 1350.0),
        bar("2026-12-16T09:10:00+07:00", 1353.0),
        bar("not a time"),
        bar(None),
        bar(pd.NaT),
        bar(float("nan")),
        {"time": "2026-12-16T09:05:00+07:00", "open": None, "high": 1, "low": 1, "close": 1},
        {"time": "2026-12-16T09:15:00+07:00", "open": 1350.0, "high": 1349.0, "low": 1340.0, "close": 1350.0},
        {"time": "2026-12-16T09:20:00+07:00", "close": 1350.0},
    ])
    bars = d.to_intraday_bars(frame, "VN30", CAL)
    assert [(b.label, b.close) for b in bars] == [("09:00", 1350.0), ("09:10", 1353.0)]


def test_intraday_contract_rolls_on_the_session_after_expiry():
    frame = Frame([bar("2026-12-18T09:00:00+07:00"), bar("2026-12-17T14:25:00+07:00"),
                   bar("2026-12-17T07:00:00Z")])  # 14:00 Vietnam on the 17th
    bars = d.to_intraday_bars(frame, "VN100", CAL)
    assert [(b.session, b.contract) for b in bars] == [
        (date(2026, 12, 17), "41I2-2026-12"), (date(2026, 12, 17), "41I2-2026-12"),
        (date(2026, 12, 18), "41I2-2027-01")]


def test_intraday_unexpected_price_unit_is_rejected():
    with pytest.raises(d.FuturesDataError) as err:
        d.to_intraday_bars(Frame([bar("2026-12-16T09:00:00+07:00")], unit="vnd"), "VN30", CAL)
    assert err.value.code == "UNEXPECTED_PRICE_UNIT"


class FakeVnstock:
    def __init__(self, frame):
        self.frame, self.calls = frame, []
        fake = self

        class Reader:
            def __init__(self, symbol):
                self.symbol = symbol

            def ohlcv(self, **kwargs):
                fake.calls.append((self.symbol, kwargs))
                return fake.frame

        class Market:
            def futures(self, symbol):
                return Reader(symbol)

        self.Market = Market


@pytest.fixture
def no_throttle(monkeypatch):
    import app.market
    monkeypatch.setattr(app.market, "throttle_provider", lambda: None)


def test_fetch_front_month_intraday_calls_vnstock_with_a_covering_limit(monkeypatch, no_throttle):
    fake = FakeVnstock(Frame([bar("2026-12-16T09:00:00+07:00"), bar("2026-12-16T14:30:00+07:00")]))
    monkeypatch.setattr(d, "_vnstock", lambda: fake)
    bars = d.fetch_front_month_intraday("VN30", date(2026, 12, 14), date(2026, 12, 16), CAL)
    assert [b.label for b in bars] == ["09:00"] and bars[0].contract == "41I1-2026-12"
    symbol, kwargs = fake.calls[0]
    assert symbol == "VN30F1M"
    assert kwargs["start"] == "2026-12-14" and kwargs["end"] == "2026-12-16" and kwargs["interval"] == "5m"
    assert kwargs["limit"] >= 3 * d.BARS_PER_SESSION_5M


def test_fetch_front_month_intraday_without_bars_is_no_data(monkeypatch, no_throttle):
    monkeypatch.setattr(d, "_vnstock", lambda: FakeVnstock(Frame([bar("2026-12-16T14:45:00+07:00")])))
    with pytest.raises(d.FuturesDataError) as err:
        d.fetch_front_month_intraday("VN30", date(2026, 12, 16), date(2026, 12, 16), CAL)
    assert err.value.code == "NO_DATA"


def test_fetch_front_month_intraday_rejects_unknown_underlying():
    with pytest.raises(d.FuturesDataError) as err:
        d.fetch_front_month_intraday("VNX", date(2026, 12, 16), date(2026, 12, 16), CAL)
    assert err.value.code == "UNKNOWN_UNDERLYING"
