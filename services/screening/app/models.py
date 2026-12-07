"""SQLAlchemy models. Screening persists ONLY scoring results per run_id.
Raw prices are never stored (docs/decisions/0002-no-price-storage.md)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class ScreeningRun(Base):
    __tablename__ = "screening_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slot: Mapped[str] = mapped_column(String(8), nullable=False, default="ALL")
    target_session: Mapped[str | None] = mapped_column(String(10), nullable=True)
    data_session: Mapped[str | None] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RUNNING")
    symbol_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ScreeningResult(Base):
    __tablename__ = "screening_results"
    __table_args__ = (UniqueConstraint("run_id", "symbol", name="uq_screening_results_run_symbol"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("screening_runs.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rank_overall: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank_distribution: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    strong_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    accumulation_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    distribution_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    assessment: Mapped[str] = mapped_column(String(16), nullable=False, default="NEUTRAL")
    hard_pass: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ranking_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PublishedScreening(Base):
    __tablename__ = "published_screenings"

    slot: Mapped[str] = mapped_column(String(8), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("screening_runs.id"), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuantShadowRun(Base):
    """One shadow evaluation of the quant board at a cutoff. Never published."""

    __tablename__ = "quant_shadow_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slot: Mapped[str] = mapped_column(String(8), nullable=False)
    cutoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="RUNNING")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuantShadowPick(Base):
    """A forecast and its list membership. Forecasts are model outputs, not prices."""

    __tablename__ = "quant_shadow_picks"
    __table_args__ = (UniqueConstraint("run_id", "board", "instrument_id", name="uq_quant_shadow_pick"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("quant_shadow_runs.id"), nullable=False, index=True)
    board: Mapped[str] = mapped_column(String(8), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(16), nullable=False)
    expected_net_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    lower_net_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_net_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    holder_risk: Mapped[float | None] = mapped_column(Float, nullable=True)


class QuantBoardPublication(Base):
    """A shadow run promoted to a public quant board. Written only by the internal
    promote endpoint, never by the shadow worker. ``board_id`` is the shadow run id."""

    __tablename__ = "quant_board_publications"

    board_id: Mapped[str] = mapped_column(ForeignKey("quant_shadow_runs.id"), primary_key=True)
    slot: Mapped[str] = mapped_column(String(8), nullable=False)
    cutoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuantPublishedBoard(Base):
    """Public pointer per slot (09, 12, 16) and LATEST. Advances only by cutoff."""

    __tablename__ = "quant_published_boards"

    slot: Mapped[str] = mapped_column(String(8), primary_key=True)
    board_id: Mapped[str] = mapped_column(ForeignKey("quant_board_publications.board_id"), nullable=False)
    cutoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
