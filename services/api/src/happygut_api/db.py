"""SQLAlchemy models of the Postgres tables the backend reads and writes, and the engine factory.

The schema itself lives in ``supabase/migrations/*.sql`` (applied with the Supabase CLI, reviewed in pull requests):
these models mirror those tables for typed queries, and ``tests/test_pg_store.py`` checks every mapped column exists
in the migrated database with a compatible type, so the two can't drift apart. Decision AR25 in
``docs/02-architecture.md``.

Only the tables the app uses are mapped. Knowledge tables are read from the seed files in memory, and audit and
cache tables are written by other jobs.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (ARRAY, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, SmallInteger, Text,
                        create_engine)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _patient_fk() -> Any:
    return ForeignKey("core.patients.id", ondelete="CASCADE")


class PatientRow(Base):
    __tablename__ = "patients"
    __table_args__ = {"schema": "core"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), unique=True)  # Supabase Auth user
    account_key: Mapped[str | None] = mapped_column(Text, unique=True)  # test accounts (the backend's own sign-in)
    public_id: Mapped[str | None] = mapped_column(Text, unique=True)  # app-level id of a test account
    diagnosis: Mapped[str] = mapped_column(Text)
    phenotypes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    state: Mapped[str] = mapped_column(Text, default="remission")
    language: Mapped[str] = mapped_column(Text, default="bn")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    display_name: Mapped[str] = mapped_column(Text, default="")
    reminder_time: Mapped[str] = mapped_column(Text, default="22:30")
    data_version: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="now()")


class MealCheckRow(Base):
    __tablename__ = "meal_checks"
    __table_args__ = {"schema": "events"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk())
    input_type: Mapped[str] = mapped_column(Text)
    input_text: Mapped[str | None] = mapped_column(Text)  # PII-scrubbed only
    dishes: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    verdict: Mapped[str] = mapped_column(Text)
    risk: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    evidence_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    explanation: Mapped[dict | None] = mapped_column(JSONB)
    engine_version: Mapped[str] = mapped_column(Text)
    model_versions: Mapped[dict] = mapped_column(JSONB, default=dict)
    prompt_versions: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class FeedbackRow(Base):
    __tablename__ = "verdict_feedback"
    __table_args__ = {"schema": "events"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meal_check_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    meal_check_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk())
    answer: Mapped[str] = mapped_column(Text)


class RedFlagRow(Base):
    __tablename__ = "red_flag_events"
    __table_args__ = {"schema": "events"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk())
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


class DiaryDayRow(Base):
    __tablename__ = "diary_days"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    entry: Mapped[dict] = mapped_column(JSONB)  # diary.DiaryEntry, validated by the API before saving
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class PendingFoodsRow(Base):
    __tablename__ = "pending_foods"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    foods: Mapped[list[dict]] = mapped_column(JSONB, default=list)


class StressPeriodRow(Base):
    __tablename__ = "stress_periods"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    type: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    start_day: Mapped[date] = mapped_column(Date)
    end_day: Mapped[date] = mapped_column(Date)


class PeriodDecisionsRow(Base):
    __tablename__ = "period_decisions"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    confirmed: Mapped[list[date]] = mapped_column(ARRAY(Date), default=list)
    rejected: Mapped[list[date]] = mapped_column(ARRAY(Date), default=list)
    manual: Mapped[list[dict]] = mapped_column(JSONB, default=list)


class WeightRow(Base):
    __tablename__ = "weights"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kg: Mapped[Decimal] = mapped_column(Numeric(5, 1))


class MedicineRow(Base):
    __tablename__ = "medicines"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(Text)
    times: Mapped[list[str]] = mapped_column(ARRAY(Text))
    every_days: Mapped[int] = mapped_column(SmallInteger, default=1)
    start_day: Mapped[date] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text, default="")


class DoseTakenRow(Base):
    __tablename__ = "doses_taken"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    medicine_id: Mapped[str] = mapped_column(Text, primary_key=True)
    time: Mapped[str] = mapped_column(Text, primary_key=True)


class AppointmentRow(Base):
    __tablename__ = "appointments"
    __table_args__ = {"schema": "core"}

    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), _patient_fk(), primary_key=True)
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    day: Mapped[date] = mapped_column(Date)
    time: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, default="")


def make_engine(url: str) -> Engine:
    """An engine for the Supabase session pooler (or any Postgres): psycopg 3, no prepared statements (the pooler's
    transaction mode doesn't support them), a small pool (free-tier connection limits) and a liveness check."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return create_engine(url, pool_size=3, max_overflow=2, pool_pre_ping=True, pool_recycle=1800,
                         connect_args={"prepare_threshold": None})
