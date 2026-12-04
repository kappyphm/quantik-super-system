"""Screening run orchestration: ``run_screening(source, session, slot, config) -> ScreeningRun``.

A run is atomic and immutable: one symbol failing never corrupts the run (it gets a
rejection reason), the result object is frozen and JSON-serialisable. No prices are
stored or written; the run only carries scores.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from types import MappingProxyType
from typing import Any

import numpy as np
import pandas as pd

from . import criteria as crit
from .composite import CompositeConfig, build_composite, cross_section_z
from .data import Listing, Prepared, PriceSource, prepare, validate_ohlcv
from .factors import FACTOR_NAMES, compute_factors, trend_r2
from .labels import LabelConfig, assign_labels
from .market_rules import DEFAULT_RULES, MarketRules
from .universe import UniverseConfig, apply_universe, pump_dump_inputs, pump_dump_score
from .validation.gates import GateReport, Tier


class Slot(StrEnum):
    AM = "AM"  # trigger 11:30, deadline 12:55, PROVISIONAL_DAILY
    PM = "PM"  # trigger 15:00, deadline 17:30, COMPLETED_DAILY


INPUT_KIND = {Slot.AM: "PROVISIONAL_DAILY", Slot.PM: "COMPLETED_DAILY"}


class ScreeningError(RuntimeError):
    """The run cannot be produced at all (no listing, no index, source failure)."""


@dataclass(frozen=True, slots=True)
class ScreeningConfig:
    rules: MarketRules = DEFAULT_RULES
    universe: UniverseConfig = field(default_factory=UniverseConfig)
    composite: CompositeConfig = field(default_factory=CompositeConfig)
    labels: LabelConfig = field(default_factory=LabelConfig)
    top_n: int = 70
    max_stale_sessions: int = 5
    history_bars: int = 400
    min_scoring_universe: int = 5
    # Validation evidence for the composite layer. Without it the tier is DESCRIPTIVE.
    gate_report: GateReport | None = None


def _freeze(d: Mapping[str, Any]) -> Mapping[str, Any]:
    return MappingProxyType(dict(d))


@dataclass(frozen=True, slots=True)
class SymbolResult:
    symbol: str
    exchange: str
    sector: str | None
    status: str  # RANKED | SCORED | REJECTED
    criteria: Mapping[str, Mapping[str, Any]]  # descriptive layer: id -> state/reason/min_sessions
    groups: Mapping[str, crit.GroupScore]
    assessment: str | None
    overall_score: float | None
    hard_pass: bool
    ranking_eligible: bool
    factor_z: Mapping[str, float | None]
    composite: float | None
    label: str | None
    label_detail: Mapping[str, Any]
    tier: Tier
    rejection_reasons: tuple[str, ...]
    price_summary: Mapping[str, Any]
    volume_context: Mapping[str, Any]
    criteria_layer: str = crit.LAYER


@dataclass(frozen=True, slots=True)
class ScreeningRun:
    run_id: str
    policy_version: str
    session: dt.date
    slot: Slot
    input_kind: str
    status: str
    generated_at: str
    data_session: str | None
    n_listed: int
    results: tuple[SymbolResult, ...]
    rankings: Mapping[str, tuple[str, ...]]
    rejection_summary: Mapping[str, int]
    composite_factors: Mapping[str, int]
    composite_tier: Tier
    layers: Mapping[str, str]

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(self)  # type: ignore[no-any-return]

    def to_json(self) -> str:
        import json

        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, allow_nan=False)

    def result(self, symbol: str) -> SymbolResult:
        for r in self.results:
            if r.symbol == symbol:
                return r
        raise KeyError(symbol)


def _jsonable(x: Any) -> Any:
    if x is None or isinstance(x, bool | int | str):
        return x
    if isinstance(x, Enum):
        return x.value
    if isinstance(x, float | np.floating):
        return float(x) if math.isfinite(float(x)) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, pd.Timestamp | dt.datetime | dt.date):
        return x.isoformat()
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _jsonable(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, Mapping):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, list | tuple | set | frozenset):
        return [_jsonable(v) for v in x]
    raise TypeError(f"not serialisable: {type(x)!r}")


def _blank(symbol: str, listing: Listing, reasons: list[str], status: str = "REJECTED") -> SymbolResult:
    return SymbolResult(
        symbol, listing.exchange.value, listing.sector, status, _freeze({}), _freeze({}), None, None,
        False, False, _freeze({}), None, None, _freeze({}), Tier.DESCRIPTIVE, tuple(reasons),
        _freeze({}), _freeze({}),
    )


def _clean_bars(df: pd.DataFrame, session: dt.date, n: int) -> pd.DataFrame:
    if isinstance(df.index, pd.DatetimeIndex):
        df = df[df.index <= pd.Timestamp(session)]
        return df.iloc[-n:]
    return df


def _index_close(idx: pd.DataFrame, session: dt.date, n: int) -> pd.Series:
    if "close" not in idx.columns or not isinstance(idx.index, pd.DatetimeIndex):
        raise ScreeningError("INDEX_UNAVAILABLE")
    s = idx["close"].astype(float)
    s = s[(s.index <= pd.Timestamp(session)) & np.isfinite(s) & (s > 0)]
    s = s[~s.index.duplicated(keep="last")].sort_index().iloc[-n:]
    if len(s) < 2:
        raise ScreeningError("INDEX_UNAVAILABLE")
    return s


def _price_volume_summary(p: Prepared) -> tuple[dict[str, Any], dict[str, Any]]:
    c = p.bars["close"]
    last = p.bars.index[-1]
    price = {
        "bar_date": last.date().isoformat(),
        "close": float(c.iloc[-1]),
        "pct_change_1d": float(p.ret.iloc[-1]) if len(p.ret) > 1 else None,
        "ceiling_locked": bool(p.ceil.iloc[-1]),
        "floor_locked": bool(p.floor.iloc[-1]),
    }
    vol = {
        "avg_volume_20": float(p.bars["volume"].iloc[-20:].mean()),
        "adv20_value_vnd": float(np.median(p.value.iloc[-20:])),
    }
    return price, vol


def run_screening(
    source: PriceSource,
    session: dt.date,
    slot: Slot,
    config: ScreeningConfig | None = None,
    *,
    run_id: str | None = None,
    now: dt.datetime | None = None,
) -> ScreeningRun:
    cfg = config or ScreeningConfig()
    slot = Slot(slot)
    try:
        listing = {item.symbol: item for item in source.listing()}
        raw_index = source.fetch_index(session)
        raw = source.fetch_ohlcv(list(listing), session) if listing else {}
    except ScreeningError:
        raise
    except Exception as exc:
        raise ScreeningError(f"SOURCE_FAILURE:{type(exc).__name__}") from exc
    if not listing:
        raise ScreeningError("EMPTY_LISTING")
    index_close = _index_close(raw_index, session, cfg.history_bars)
    calendar = index_close.index

    prepared: dict[str, Prepared] = {}
    partial: dict[str, SymbolResult] = {}  # symbols with criteria but not in the scored universe
    crit_by: dict[str, dict[str, crit.CriterionResult]] = {}
    reasons: dict[str, list[str]] = {s: [] for s in listing}
    hard: dict[str, bool] = {}

    for sym, lst in listing.items():
        try:
            df = raw.get(sym)
            if df is not None and not isinstance(df, pd.DataFrame):
                partial[sym] = _blank(sym, lst, ["INVALID_OHLCV:NOT_A_FRAME"])
                continue
            if df is None or len(df) == 0:
                partial[sym] = _blank(sym, lst, ["NO_DATA"])
                continue
            bars = _clean_bars(df, session, cfg.history_bars)
            if not isinstance(bars.index, pd.DatetimeIndex) or len(bars) == 0:
                partial[sym] = _blank(sym, lst, ["NO_DATA"])
                continue
            stale = int((calendar > bars.index[-1]).sum())
            crit_by[sym] = crit.evaluate_criteria(bars, index_close)
            hard[sym] = crit.hard_pass(bars) if validate_ohlcv(bars).ok else False
            v = validate_ohlcv(bars)
            if not v.ok:
                reasons[sym] += [f"INVALID_OHLCV:{r}" for r in v.reasons]
                continue
            if stale > cfg.max_stale_sessions:
                reasons[sym].append("STALE_DATA")
                continue
            prepared[sym] = prepare(sym, bars, lst.exchange, cfg.rules)
            if not hard[sym]:
                reasons[sym].append("SCREENING_LOW_LIQUIDITY")
        except Exception as exc:  # noqa: BLE001 - isolate one symbol's failure from the run
            partial[sym] = _blank(sym, lst, [f"PROCESSING_ERROR:{type(exc).__name__}"])
            crit_by.pop(sym, None)

    gates, _ = apply_universe(prepared, cfg.universe) if prepared else ({}, pd.Series(dtype=float))
    universe = [s for s, g in gates.items() if g.passed]
    for s, g in gates.items():
        if not g.passed:
            reasons[s] += [r for r in g.reasons if r not in reasons[s]]

    z_df = pd.DataFrame()
    composite = pd.Series(dtype=float)
    labels: dict[str, Any] = {}
    if len(universe) >= cfg.min_scoring_universe:
        try:
            z_df, composite, labels = _score_universe(universe, prepared, listing, index_close, cfg)
        except Exception as exc:  # noqa: BLE001 - scoring failure must not void criteria results
            for s in universe:
                reasons[s].append(f"COMPOSITE_FAILED:{type(exc).__name__}")
            universe = []
    else:
        for s in universe:
            reasons[s].append("UNIVERSE_TOO_SMALL")
        universe = []

    tier = cfg.gate_report.tier if cfg.gate_report else Tier.DESCRIPTIVE
    results: list[SymbolResult] = []
    for sym, lst in listing.items():
        if sym in partial:
            results.append(partial[sym])
            continue
        cres = crit_by[sym]
        groups = crit.score_groups(cres, hard.get(sym, False))
        scored = sym in composite.index and np.isfinite(composite.get(sym, np.nan))
        lab = labels.get(sym)
        in_scope = sym in universe
        price: Mapping[str, Any] = {}
        vol: Mapping[str, Any] = {}
        if sym in prepared:
            price, vol = _price_volume_summary(prepared[sym])
        eligible = all(g.ranking_eligible for g in groups.values())
        rr = tuple(reasons[sym])
        status = "REJECTED" if sym not in prepared else ("RANKED" if eligible and not rr else "SCORED")
        results.append(
            SymbolResult(
                symbol=sym,
                exchange=lst.exchange.value,
                sector=lst.sector,
                status=status,
                criteria=_freeze(
                    {
                        cid: _freeze({"state": r.state.value, "reason": r.reason.value if r.reason else None,
                                      "min_sessions": r.min_sessions, "group": crit.RULES[cid][0]})
                        for cid, r in cres.items()
                    }
                ),
                groups=_freeze(groups),
                assessment=crit.assess(groups),
                overall_score=crit.overall_score(groups),
                hard_pass=hard.get(sym, False),
                ranking_eligible=eligible,
                factor_z=_freeze({k: (float(z_df.loc[sym, k]) if in_scope and np.isfinite(z_df.loc[sym, k]) else None)
                                  for k in FACTOR_NAMES} if in_scope else {}),
                composite=float(composite[sym]) if in_scope and scored else None,
                label=lab.label if lab and in_scope else None,
                label_detail=_freeze(
                    {"khoe": lab.khoe, "gem": lab.gem, "strength_score": lab.strength_score,
                     "failed_khoe": lab.failed_khoe, "failed_gem": lab.failed_gem,
                     "unavailable": lab.unavailable} if lab and in_scope else {}
                ),
                tier=tier if in_scope and scored else Tier.DESCRIPTIVE,
                rejection_reasons=rr,
                price_summary=_freeze(price),
                volume_context=_freeze(vol),
            )
        )

    ranked = [r for r in results if r.status == "RANKED"]
    overall = sorted(ranked, key=lambda r: (-(r.overall_score or 0.0), r.groups["distribution"].score, r.symbol))
    dist = sorted(ranked, key=lambda r: (-r.groups["distribution"].score, r.symbol))
    rej_count: dict[str, int] = {}
    for r in results:
        for x in r.rejection_reasons:
            key = x.split(":")[0]
            rej_count[key] = rej_count.get(key, 0) + 1
    data_session = max((p.bars.index[-1] for p in prepared.values()), default=None)
    return ScreeningRun(
        run_id=run_id or str(uuid.uuid4()),
        policy_version=crit.POLICY_VERSION,
        session=session,
        slot=slot,
        input_kind=INPUT_KIND[slot],
        status="COMPLETED",
        generated_at=(now or dt.datetime.now(dt.UTC)).isoformat(),
        data_session=data_session.date().isoformat() if data_session is not None else None,
        n_listed=len(listing),
        results=tuple(results),
        rankings=_freeze(
            {"overall": tuple(r.symbol for r in overall[: cfg.top_n]),
             "distribution": tuple(r.symbol for r in dist[: cfg.top_n])}
        ),
        rejection_summary=_freeze(rej_count),
        composite_factors=_freeze({k: int(v) for k, v in cfg.composite.signs.items()}),
        composite_tier=tier,
        layers=_freeze({"criteria": crit.LAYER, "factors": "composite_" + tier.value.lower()}),
    )


def _score_universe(
    universe: list[str],
    prepared: Mapping[str, Prepared],
    listing: Mapping[str, Listing],
    index_close: pd.Series,
    cfg: ScreeningConfig,
) -> tuple[pd.DataFrame, pd.Series, dict[str, Any]]:
    mret = index_close.pct_change(fill_method=None)
    per: dict[str, pd.DataFrame] = {}
    for s in universe:
        per[s] = compute_factors(prepared[s], mret)
    panel = {k: pd.DataFrame({s: per[s][k] for s in universe}) for k in FACTOR_NAMES}
    t = panel["high52"].index[-1]
    raw = pd.DataFrame({k: panel[k].loc[t] for k in FACTOR_NAMES})
    z_df = cross_section_z(raw, cfg.composite)
    sectors = pd.Series({s: listing[s].sector for s in universe}, dtype=object)
    composite, _ = build_composite(z_df, cfg.composite, sectors=sectors)

    def per_symbol(fn: Any) -> pd.Series:
        return pd.Series({s: fn(prepared[s]) for s in universe}, dtype=float)

    pdi = pd.DataFrame({s: pump_dump_inputs(prepared[s]) for s in universe}).T
    pdsc = pump_dump_score(pdi)
    labels = assign_labels(
        universe=universe,
        panel=panel,
        t=t,
        adv20=per_symbol(lambda p: float(np.median(p.value.iloc[-20:]))),
        av=pdi["av"].astype(float),
        pd_score=pdsc,
        pd_excluded=set(),
        ma50=per_symbol(lambda p: p.bars["close"].iloc[-50:].mean()),
        ma200=per_symbol(lambda p: p.bars["close"].iloc[-200:].mean()),
        close=per_symbol(lambda p: p.bars["close"].iloc[-1]),
        r2_120=per_symbol(lambda p: abs(trend_r2(p.price.iloc[-120:], 120).iloc[-1])),
        ret20=per_symbol(lambda p: p.price.iloc[-1] / p.price.iloc[-21] - 1.0),
        max1=per_symbol(lambda p: p.ret.iloc[-21:].max()),
        limit=per_symbol(lambda p: cfg.rules.limit(p.exchange)),
        cfg=cfg.labels,
        rules=cfg.rules,
    )
    return z_df, composite, labels
