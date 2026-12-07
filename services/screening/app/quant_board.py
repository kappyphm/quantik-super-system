"""Public quant board: controlled promotion of shadow runs and v2 read models.

A shadow run becomes a public board only through ``promote_board`` (internal
endpoint, gated by ``QUANTIK_QUANT_PUBLIC_ENABLED``). The shadow worker never
writes ``quant_board_publications`` or ``quant_published_boards``. Pointers for
the slot and for LATEST advance only by cutoff and move in one transaction.
"""
from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import QuantBoardPublication, QuantPublishedBoard, QuantShadowPick, QuantShadowRun
from app.research.data import POINT_IN_TIME
from app.research.model import VN_TZ
from app.research.walk_forward import FoldStatus

PUBLIC_SLOTS = {"Q09": "09", "Q12": "12", "Q16": "16"}
LATEST = "LATEST"
POINTER_SLOTS = ("09", "12", "16", LATEST)
MAX_PICKS = 5
REQUIRED_META = ("data_watermark", "pick_details", "listing_coverage")


class PromotionError(Exception):
    def __init__(self, status_code: int, code: str) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code


def _vn(value: datetime) -> datetime:
    # SQLite drops the offset; shadow and promotion write Asia/Ho_Chi_Minh times.
    return value.replace(tzinfo=VN_TZ) if value.utcoffset() is None else value.astimezone(VN_TZ)


def _lock(session: Session) -> None:
    if session.get_bind().dialect.name == "postgresql":
        digest = hashlib.sha256(b"quantik-quant-promote").digest()
        key = int.from_bytes(digest[:8], "big", signed=True)
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})


def promote_board(session: Session, run_id: str, now: datetime) -> dict:
    """Publish a COMPLETED shadow run. Caller owns the transaction."""
    _lock(session)
    run = session.get(QuantShadowRun, run_id)
    if run is None:
        raise PromotionError(404, "SHADOW_RUN_NOT_FOUND")
    if run.status != "COMPLETED":
        raise PromotionError(409, "SHADOW_RUN_NOT_COMPLETED")
    slot = PUBLIC_SLOTS.get(run.slot)
    if slot is None:
        raise PromotionError(409, "SHADOW_SLOT_NOT_PUBLIC")
    meta = run.meta or {}
    if any(meta.get(key) is None for key in REQUIRED_META) or meta.get("fold_status") != FoldStatus.READY:
        raise PromotionError(409, "SHADOW_RUN_INCOMPLETE")
    # A current-only universe carries survivorship bias (ADR 0012).
    if meta["listing_coverage"] != POINT_IN_TIME:
        raise PromotionError(409, "UNIVERSE_NOT_POINT_IN_TIME")
    cutoff = _vn(run.cutoff_at)

    existing = session.get(QuantBoardPublication, run_id)
    if existing is not None:
        return {"board_id": run_id, "slot": slot, "cutoff_at": cutoff.isoformat(), "duplicate": True,
                "pointers": _pointers_for(session, run_id)}

    current = session.get(QuantPublishedBoard, slot)
    if current is not None and _vn(current.cutoff_at) >= cutoff:
        raise PromotionError(409, "POINTER_WOULD_REGRESS")

    published_at = now.astimezone(VN_TZ)
    session.add(QuantBoardPublication(board_id=run_id, slot=slot, cutoff_at=run.cutoff_at, published_at=published_at))
    session.flush()
    moved = []
    for pointer_slot in (slot, LATEST):
        pointer = session.get(QuantPublishedBoard, pointer_slot)
        if pointer is None:
            session.add(QuantPublishedBoard(
                slot=pointer_slot, board_id=run_id, cutoff_at=run.cutoff_at, published_at=published_at))
        elif _vn(pointer.cutoff_at) < cutoff:
            pointer.board_id, pointer.cutoff_at, pointer.published_at = run_id, run.cutoff_at, published_at
        else:
            continue
        moved.append(pointer_slot)
    session.flush()
    return {"board_id": run_id, "slot": slot, "cutoff_at": cutoff.isoformat(), "duplicate": False,
            "pointers": moved}


def _pointers_for(session: Session, board_id: str) -> list[str]:
    rows = session.scalars(select(QuantPublishedBoard).where(QuantPublishedBoard.board_id == board_id)).all()
    return sorted(row.slot for row in rows)


def published_board(session: Session, slot: str) -> tuple[QuantShadowRun, QuantBoardPublication] | None:
    pointer = session.get(QuantPublishedBoard, slot)
    if pointer is None:
        return None
    return get_published(session, pointer.board_id)


def get_published(session: Session, board_id: str) -> tuple[QuantShadowRun, QuantBoardPublication] | None:
    publication = session.get(QuantBoardPublication, board_id)
    if publication is None:
        return None
    run = session.get(QuantShadowRun, board_id)
    if run is None:
        return None
    return run, publication


def _board_picks(session: Session, run: QuantShadowRun) -> dict[str, list[QuantShadowPick]]:
    picks = session.scalars(select(QuantShadowPick).where(QuantShadowPick.run_id == run.id)
                            .order_by(QuantShadowPick.board, QuantShadowPick.rank)).all()
    return {board: [p for p in picks if p.board == board][:MAX_PICKS] for board in ("GOOD", "AVOID")}


def board_header(session: Session, run: QuantShadowRun, publication: QuantBoardPublication,
                 picks: dict[str, list[QuantShadowPick]] | None = None) -> dict:
    meta = run.meta or {}
    params = meta.get("params") or {}
    cutoff = _vn(run.cutoff_at)
    picks = picks if picks is not None else _board_picks(session, run)
    header = {
        "board_id": run.id,
        "slot": publication.slot,
        "cutoff_at": cutoff.isoformat(),
        "published_at": _vn(publication.published_at).isoformat(),
        "data_watermark": meta.get("data_watermark"),
        "model": {
            "factor_version": str(params.get("factor_version", "")),
            "risk_version": str(params.get("risk_version", "")),
            "params_hash": str(meta.get("params_hash", "")),
            "code_version": str(meta.get("code_version", "unknown")),
        },
        "listing_coverage": meta.get("listing_coverage"),
        "good_count": len(picks["GOOD"]),
        "avoid_count": len(picks["AVOID"]),
    }
    if params.get("horizon") is not None:
        header["horizon_sessions"] = int(params["horizon"])
    if params.get("roundtrip_cost") is not None:
        header["roundtrip_cost"] = float(params["roundtrip_cost"])
    return header


def _pick(pick: QuantShadowPick, details: dict) -> dict:
    detail = details.get(pick.instrument_id) or {}
    has_forecast = pick.expected_net_return is not None
    return {
        "rank": pick.rank,
        "symbol": pick.instrument_id,
        "exchange": detail.get("exchange"),
        "expected_net_return": pick.expected_net_return,
        "lower_net_return": pick.lower_net_return,
        "upper_net_return": pick.upper_net_return,
        "holder_risk": pick.holder_risk,
        "drivers": list(detail.get("drivers") or [])[:3] if has_forecast else [],
    }


def board_body(session: Session, run: QuantShadowRun, publication: QuantBoardPublication) -> dict:
    details = (run.meta or {}).get("pick_details") or {}
    picks = _board_picks(session, run)
    return {
        "header": board_header(session, run, publication, picks),
        "good": [_pick(p, details) for p in picks["GOOD"]],
        "avoid": [_pick(p, details) for p in picks["AVOID"]],
    }
