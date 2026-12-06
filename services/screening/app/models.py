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


class SignalMonitor(Base):
    """Cross-sectional aggregates of how a board predicted realised returns.

    No per-symbol return or price is stored (docs/decisions/0011)."""

    __tablename__ = "screening_signal_monitor"
    __table_args__ = (UniqueConstraint("run_id", "board", "horizon", name="uq_signal_monitor_run_board_horizon"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("screening_runs.id"), nullable=False, index=True)
    target_session: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    board: Mapped[str] = mapped_column(String(16), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    n: Mapped[int] = mapped_column(Integer, nullable=False)
    rank_ic: Mapped[float | None] = mapped_column(Float, nullable=True)
    aligned_ic: Mapped[float | None] = mapped_column(Float, nullable=True)
    quintile_spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
