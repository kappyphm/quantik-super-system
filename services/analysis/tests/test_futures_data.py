"""Provider rows to labelled futures bars; no network."""
from datetime import date

import pytest

from app.futures import ExpiryCalendar
from app.futures import data as d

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
