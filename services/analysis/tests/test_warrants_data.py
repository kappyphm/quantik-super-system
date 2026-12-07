"""vnstock rows to warrant terms and VND bars, and the provider calls, on a fake vnstock; no network."""
import sys
import types
from datetime import date

import pytest

from app.futures.contracts import ExpiryCalendar
from app.warrants import data as d

CAL = ExpiryCalendar()


class Frame:
    def __init__(self, rows, unit="thousand_vnd"):
        self.rows, self.attrs = rows, ({"price_unit": unit} if unit is not None else {})

    def to_dict(self, orient):
        assert orient == "records"
        return list(self.rows)


def term_row(symbol="CFPT2601", **extra):
    # Columns of Reference("ssi").warrant.list() in vnstock 6.0.2; exercise_price in thousands of đồng.
    return {"symbol": symbol, "name": "CW FPT", "underlying_symbol": "FPT", "exercise_price": 99.0,
            "conversion_ratio": "8:1", "listing_date": "2026-01-15", "last_trading_date": "2026-06-26",
            "maturity_date": "2026-06-30", "listed_shares": 5_000_000, "exchange": "HOSE", **extra}


def bar_row(day, close):
    return {"time": f"{day}T00:00:00+07:00", "open": close, "high": close + 0.05, "low": close - 0.05,
            "close": close, "volume": 12_000}


def test_terms_in_vnd_with_the_conversion_ratio():
    t = d.to_terms(term_row(), 1000.0, CAL)
    assert (t.symbol, t.underlying, t.strike, t.ratio) == ("CFPT2601", "FPT", 99_000.0, 8.0)
    assert t.maturity_date == date(2026, 6, 30) and t.last_trading_date == date(2026, 6, 26)
    assert not t.last_trading_date_inferred and t.issuer is None and t.exchange == "HOSE"


def test_missing_last_trading_date_is_inferred_two_sessions_before_maturity():
    t = d.to_terms(term_row(last_trading_date=None), 1000.0, CAL)
    assert t.last_trading_date == date(2026, 6, 26) and t.last_trading_date_inferred


@pytest.mark.parametrize("missing", ["underlying_symbol", "exercise_price", "conversion_ratio", "maturity_date"])
def test_incomplete_terms(missing):
    with pytest.raises(d.WarrantDataError) as err:
        d.to_terms(term_row(**{missing: None}), 1000.0, CAL)
    assert err.value.code == "CW_TERMS_MISSING"


def test_terms_list_skips_incomplete_rows():
    frame = Frame([term_row(), term_row("CHPG2601", underlying_symbol=""), term_row("CHPG2602")])
    assert [t.symbol for t in d.to_terms_list(frame, CAL)] == ["CFPT2601", "CHPG2602"]


def test_bars_are_converted_to_vnd_sorted_and_cleaned():
    frame = Frame([bar_row("2026-03-03", 1.25), bar_row("2026-03-02", 1.2), {"time": "2026-03-04", "close": None},
                   {"close": 1.0}, bar_row("2026-03-05", 0)])
    bars = d.to_bars(frame)
    assert [b.session for b in bars] == [date(2026, 3, 2), date(2026, 3, 3)]
    assert bars[0].close == pytest.approx(1_200.0) and bars[1].volume == 12_000


def test_price_units():
    assert d.to_bars(Frame([bar_row("2026-03-02", 1200)], unit="dong"))[0].close == 1200
    assert d.to_bars(Frame([bar_row("2026-03-02", 1.2)], unit=None))[0].close == pytest.approx(1200)
    with pytest.raises(d.WarrantDataError) as err:
        d.to_bars(Frame([bar_row("2026-03-02", 1.2)], unit="point"))
    assert err.value.code == "UNEXPECTED_PRICE_UNIT"


class ProviderError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


@pytest.mark.parametrize("exc, code", [
    (ProviderError("Chưa có khoá: SSI_API_KEY, SSI_API_SECRET", "VNSTOCK_CREDENTIAL_MISSING"),
     "SSI_CREDENTIAL_MISSING"),
    (ProviderError("dnse không có asset 'warrant'", "VNSTOCK_INPUT_SOURCE_PARAM"), "SOURCE_UNSUPPORTED"),
    (ProviderError("401 unauthorized", "VNSTOCK_SOURCE"), "PROVIDER_AUTH_FAILED"),
    (TimeoutError("read timeout"), "PROVIDER_ERROR"),
])
def test_provider_errors_are_mapped(exc, code):
    def boom():
        raise exc
    with pytest.raises(d.WarrantDataError) as err:
        d._call(boom, "ssi")
    assert err.value.code == code


@pytest.fixture()
def fake_vnstock(monkeypatch):
    """Records the calls the loader makes on the vnstock 6 surface: Reference(src).warrant.list(),
    Market(src).warrant(sym).ohlcv(...), Market(src).equity(sym).ohlcv(...)."""
    calls = []

    class Instrument:
        def __init__(self, source, group, symbol):
            self.key = (source, group, symbol)

        def ohlcv(self, **kw):
            calls.append((*self.key, "ohlcv", kw))
            if self.key[2] == "EMPTY":
                return Frame([])
            return Frame([bar_row("2026-03-02", 1.2), bar_row("2026-03-03", 1.3)])

    class Market:
        def __init__(self, source):
            self.source = source

        def __getattr__(self, group):
            return lambda symbol: Instrument(self.source, group, symbol)

    class Reference:
        def __init__(self, source):
            self.warrant = types.SimpleNamespace(list=lambda: calls.append((source, "warrant", "list")) or Frame(
                [term_row(), term_row("CHPG2601", underlying_symbol="HPG")]))

    module = types.SimpleNamespace(Market=Market, Reference=Reference)
    monkeypatch.setitem(sys.modules, "vnstock", module)
    return calls


def test_loader_uses_ssi_for_warrants_and_dnse_for_the_underlying(fake_vnstock):
    t = d.fetch_terms("cfpt2601", CAL)
    assert t.strike == 99_000 and fake_vnstock[-1] == ("ssi", "warrant", "list")
    bars = d.fetch_warrant_bars("CFPT2601", date(2026, 3, 1), date(2026, 3, 4))
    assert bars[-1].close == pytest.approx(1_300)
    assert fake_vnstock[-1] == ("ssi", "warrant", "CFPT2601", "ohlcv",
                                {"start": "2026-03-01", "end": "2026-03-04", "interval": "1D"})
    d.fetch_underlying_bars("FPT", date(2026, 3, 1), date(2026, 3, 4))
    assert fake_vnstock[-1][:3] == ("dnse", "equity", "FPT")


def test_unknown_warrant_and_empty_underlying(fake_vnstock):
    with pytest.raises(d.WarrantDataError) as err:
        d.fetch_terms("CVNM2601", CAL)
    assert err.value.code == "UNKNOWN_WARRANT"
    with pytest.raises(d.WarrantDataError) as err:
        d.fetch_underlying_bars("EMPTY", date(2026, 3, 1), date(2026, 3, 4))
    assert err.value.code == "NO_DATA"
    assert [t.symbol for t in d.fetch_warrant_list(CAL, "hpg")] == ["CHPG2601"]


def test_missing_library(monkeypatch):
    monkeypatch.setitem(sys.modules, "vnstock", None)
    with pytest.raises(d.WarrantDataError) as err:
        d.fetch_terms("CFPT2601", CAL)
    assert err.value.code == "VNSTOCK_NOT_INSTALLED"


def test_installed_vnstock_reads_the_routes_and_columns_the_loader_uses():
    vnstock = pytest.importorskip("vnstock")
    import json

    from vnstock import _core, sources

    assert d.TERMS_SOURCE in sources.readers("reference.warrant.list")
    assert d.WARRANT_BARS_SOURCE in sources.readers("market.warrant.ohlcv")
    assert d.UNDERLYING_SOURCE in sources.readers("market.equity.ohlcv")
    listing = json.loads(_core.contract_route("reference.warrant.list"))
    assert {"symbol", "underlying_symbol", "exercise_price", "conversion_ratio", "last_trading_date",
            "maturity_date"} <= set(listing["columns"])
    assert listing["units"]["exercise_price"] == "thousand_vnd"
    bars = json.loads(_core.contract_route("market.warrant.ohlcv"))
    assert bars["units"]["close"] == "thousand_vnd"
    assert callable(vnstock.Reference) and callable(vnstock.Market)
