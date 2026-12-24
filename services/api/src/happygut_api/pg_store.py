"""Postgres storage for everything the app keeps: profiles, meal checks, the diary, periods, weight, medicines,
doses and appointments (decision AR25).

It talks to Supabase Postgres (or any Postgres with ``supabase/migrations`` applied) as the backend user through
SQLAlchemy models (``db.py``). The ``core`` and ``events`` schemas aren't exposed through Supabase's Data API, and
every query is scoped by a patient id that comes from the verified sign-in, never from the request.

Each call runs in one short transaction on a worker thread (``asyncio.to_thread``), so the synchronous psycopg
driver works under every event loop, including Windows'. The app's ids are kept as they are: a test account's
patient id like ``patient-nusrat`` maps to a stable UUID (``patient_uuid``) and is stored in ``public_id``.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Collection
from datetime import date, datetime
from decimal import Decimal
from typing import Any, TypeVar

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from happygut_engine import Component, Diagnosis, DiseaseState, ManualFlare, PersonalEvidence

from .care import AppointmentOut, MedicationOut
from .db import (AppointmentRow, DiaryDayRow, DoseTakenRow, FeedbackRow, MealCheckRow, MedicineRow, PatientRow,
                 PendingFoodsRow, PeriodDecisionsRow, RedFlagRow, StressPeriodRow, WeightRow, make_engine)
from .diary import DiaryEntry, DiaryFood, StressPeriodOut
from .sample_dates import SampleMove
from .store import MealCheckRecord, Patient, PeriodDecisions

T = TypeVar("T")
_NAMESPACE = uuid.UUID("5b2f6c1e-3a7d-4c0b-9e51-0d8a4f2b7c63")  # fixed: the same app id always maps to the same UUID

# Tables cleared when a person deletes their records (the profile row stays so they can sign in again).
_PERSONAL = (DoseTakenRow, MedicineRow, AppointmentRow, WeightRow, PeriodDecisionsRow, StressPeriodRow,
             PendingFoodsRow, DiaryDayRow, FeedbackRow, RedFlagRow, MealCheckRow)


def _uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


def patient_uuid(patient_id: str) -> uuid.UUID:
    """The database id for an app patient id: itself when it is a UUID, else a stable UUID derived from it."""
    return _uuid(patient_id) or uuid.uuid5(_NAMESPACE, f"happygut:{patient_id}")


def _patient(row: PatientRow) -> Patient:
    return Patient(row.public_id or str(row.id), Diagnosis(row.diagnosis), DiseaseState(row.state),
                   frozenset(row.phenotypes or ()), row.language, bool(row.is_synthetic), row.display_name or "",
                   row.reminder_time or "22:30")


def _record(row: MealCheckRow, patient_id: str) -> MealCheckRecord:
    return MealCheckRecord(
        patient_id=patient_id, input_type=row.input_type, input_text=row.input_text, dishes=list(row.dishes or []),
        verdict=row.verdict, risk=float(row.risk or 0), confidence=float(row.confidence or 0),
        evidence_ids=list(row.evidence_ids or []), explanation=dict(row.explanation or {}),
        engine_version=row.engine_version, model_versions=dict(row.model_versions or {}),
        prompt_versions=dict(row.prompt_versions or {}), is_synthetic=bool(row.is_synthetic), id=str(row.id),
        created_at=row.created_at)


class PostgresStore:
    """The ``Store`` protocol on Postgres. ``persistent`` tells the demo seeding that records survive a restart."""

    persistent = True

    def __init__(self, dsn_or_engine: str | Engine):
        self.engine = make_engine(dsn_or_engine) if isinstance(dsn_or_engine, str) else dsn_or_engine

    # ------------------------------------------------------------------ plumbing

    def _tx(self, fn: Callable[[Session], T]) -> T:
        with Session(self.engine, expire_on_commit=False) as s, s.begin():
            return fn(s)

    async def _run(self, fn: Callable[[Session], T]) -> T:
        return await asyncio.to_thread(self._tx, fn)

    @staticmethod
    def _bump(s: Session, pid: uuid.UUID) -> None:
        s.execute(update(PatientRow).where(PatientRow.id == pid).values(data_version=PatientRow.data_version + 1))

    # ------------------------------------------------------------------ patients

    async def patient_for_user(self, user_id: str) -> Patient | None:
        uid = _uuid(user_id)
        where = PatientRow.user_id == uid if uid else PatientRow.account_key == user_id

        def q(s: Session) -> Patient | None:
            row = s.scalars(select(PatientRow).where(where)).first()
            return _patient(row) if row else None
        return await self._run(q)

    async def all_patients(self) -> list[Patient]:
        return await self._run(lambda s: [_patient(r) for r in s.scalars(select(PatientRow).order_by(PatientRow.created_at))])

    async def add_patient(self, user_id: str, patient: Patient) -> None:
        """Create (or refresh) a patient for a login: a Supabase Auth user id, or a test account's key."""
        uid = _uuid(user_id)
        values = dict(id=patient_uuid(patient.id), user_id=uid, account_key=None if uid else user_id,
                      public_id=None if _uuid(patient.id) else patient.id, diagnosis=patient.diagnosis.value,
                      phenotypes=sorted(patient.phenotypes), state=patient.state.value, language=patient.language,
                      is_synthetic=patient.is_synthetic, display_name=patient.display_name,
                      reminder_time=patient.reminder_time)
        stmt = insert(PatientRow).values(**values)
        stmt = stmt.on_conflict_do_update(index_elements=[PatientRow.id], set_={
            k: stmt.excluded[k] for k in values if k != "id"} | {"data_version": PatientRow.data_version + 1})
        await self._run(lambda s: s.execute(stmt))

    async def update_patient(self, patient_id: str, language: str | None, reminder_time: str | None,
                             diagnosis: Diagnosis | None = None, phenotypes: frozenset[str] | None = None) -> Patient | None:
        pid = patient_uuid(patient_id)

        def q(s: Session) -> Patient | None:
            row = s.get(PatientRow, pid)
            if row is None:
                return None
            row.language = language or row.language
            row.reminder_time = reminder_time or row.reminder_time
            row.diagnosis = (diagnosis or Diagnosis(row.diagnosis)).value
            if phenotypes is not None:
                row.phenotypes = sorted(phenotypes)
            row.data_version += 1
            return _patient(row)
        return await self._run(q)

    async def reset_patient(self, patient_id: str, keep_account: bool = True) -> None:
        """Delete everything stored for one patient. The profile row stays either way (a restored test account is
        then refreshed by ``add_patient``), so the data version only grows and caches keyed on it always miss."""
        pid = patient_uuid(patient_id)

        def q(s: Session) -> None:
            for table in _PERSONAL:
                s.execute(delete(table).where(table.patient_id == pid))
            self._bump(s, pid)
        await self._run(q)

    async def data_version(self, patient_id: str) -> int:
        pid = patient_uuid(patient_id)
        return await self._run(lambda s: s.scalar(select(PatientRow.data_version).where(PatientRow.id == pid)) or 0)

    async def personal_evidence(self, patient_id: str) -> dict[Component, PersonalEvidence]:
        return {}  # learned by Insights from the diary, not stored

    # ------------------------------------------------------------------ meal checks, feedback, red flags

    async def save_meal_check(self, r: MealCheckRecord) -> None:
        row = MealCheckRow(
            id=uuid.UUID(r.id), created_at=r.created_at, patient_id=patient_uuid(r.patient_id), input_type=r.input_type,
            input_text=r.input_text, dishes=r.dishes, verdict=r.verdict, risk=Decimal(str(round(r.risk, 4))),
            confidence=Decimal(str(round(r.confidence, 4))), evidence_ids=list(r.evidence_ids),
            explanation=r.explanation, engine_version=r.engine_version, model_versions=r.model_versions,
            prompt_versions=r.prompt_versions, is_synthetic=r.is_synthetic)
        await self._run(lambda s: s.add(row))

    async def update_meal_check(self, r: MealCheckRecord) -> None:
        """A meal judged again after the person confirmed a dish's ingredients. Its id, time and input stay."""
        values = dict(dishes=r.dishes, verdict=r.verdict, risk=Decimal(str(round(r.risk, 4))),
                      confidence=Decimal(str(round(r.confidence, 4))), evidence_ids=list(r.evidence_ids),
                      explanation=r.explanation, engine_version=r.engine_version, model_versions=r.model_versions,
                      prompt_versions=r.prompt_versions)
        await self._run(lambda s: s.execute(update(MealCheckRow).where(
            MealCheckRow.id == uuid.UUID(r.id), MealCheckRow.patient_id == patient_uuid(r.patient_id)).values(**values)))

    async def get_meal_check(self, patient_id: str, meal_check_id: str) -> MealCheckRecord | None:
        pid, mid = patient_uuid(patient_id), _uuid(meal_check_id)
        if mid is None:
            return None

        def q(s: Session) -> MealCheckRecord | None:
            row = s.scalars(select(MealCheckRow).where(MealCheckRow.id == mid, MealCheckRow.patient_id == pid)).first()
            return _record(row, patient_id) if row else None
        return await self._run(q)

    async def list_meal_checks(self, patient_id: str, limit: int = 30) -> list[MealCheckRecord]:
        pid = patient_uuid(patient_id)
        stmt = select(MealCheckRow).where(MealCheckRow.patient_id == pid).order_by(MealCheckRow.created_at.desc()).limit(limit)
        return await self._run(lambda s: [_record(r, patient_id) for r in s.scalars(stmt)])

    async def retime_meal_check(self, meal_check_id: str, created_at: datetime, input_type: str) -> None:
        """Sample histories date their past meal checks (demo seeding only)."""
        mid = uuid.UUID(meal_check_id)
        await self._run(lambda s: s.execute(update(MealCheckRow).where(MealCheckRow.id == mid)
                                            .values(created_at=created_at, input_type=input_type)))

    async def apply_sample_move(self, patient_id: str, move: SampleMove) -> None:
        """Bring a sample account's records forward (sample_dates.py), all in one transaction. A record a person wrote
        in the meantime wins: rows are only removed if they are still the sample's, and inserts never overwrite."""
        pid = patient_uuid(patient_id)

        def insert_new(s: Session, table: type[Any], rows: list[dict]) -> None:
            if rows:
                s.execute(insert(table).values(rows).on_conflict_do_nothing())

        def q(s: Session) -> None:
            if move.old_days:
                s.execute(delete(DiaryDayRow).where(DiaryDayRow.patient_id == pid, tuple_(
                    DiaryDayRow.day, DiaryDayRow.completed_at).in_(move.old_days)))
            insert_new(s, DiaryDayRow, [dict(patient_id=pid, day=e.day, entry=e.model_dump(mode="json"),
                                             completed_at=e.completed_at, is_synthetic=e.is_synthetic) for e in move.entries])
            for p in move.periods:
                s.execute(update(StressPeriodRow).where(StressPeriodRow.patient_id == pid, StressPeriodRow.id == p.id)
                          .values(start_day=p.start, end_day=p.end))
            for m in move.medicines:
                s.execute(update(MedicineRow).where(MedicineRow.patient_id == pid, MedicineRow.id == m.id)
                          .values(start_day=m.start))
            for a in move.appointments:
                s.execute(update(AppointmentRow).where(AppointmentRow.patient_id == pid, AppointmentRow.id == a.id)
                          .values(day=a.date))
            if move.old_weights:
                s.execute(delete(WeightRow).where(WeightRow.patient_id == pid, WeightRow.day.in_(move.old_weights)))
            insert_new(s, WeightRow, [dict(patient_id=pid, day=d, kg=Decimal(str(kg))) for d, kg in move.weights])
            insert_new(s, DoseTakenRow, [dict(patient_id=pid, day=d, medicine_id=m, time=t) for d, m, t in move.doses])
            # Feedback points at a check by id and time, so a check someone answered keeps its time.
            answered = set(s.scalars(select(FeedbackRow.meal_check_id).where(FeedbackRow.patient_id == pid)))
            for check_id, at in move.checks:
                if uuid.UUID(check_id) not in answered:
                    s.execute(update(MealCheckRow).where(MealCheckRow.id == uuid.UUID(check_id), MealCheckRow.patient_id == pid)
                              .values(created_at=at))
            s.execute(update(PeriodDecisionsRow).where(PeriodDecisionsRow.patient_id == pid)
                      .values(confirmed=sorted(move.decisions.confirmed), rejected=sorted(move.decisions.rejected)))
            self._bump(s, pid)
        await self._run(q)

    async def save_feedback(self, patient_id: str, meal_check_id: str, answer: str) -> bool:
        pid, mid = patient_uuid(patient_id), _uuid(meal_check_id)
        if mid is None:
            return False

        def q(s: Session) -> bool:
            created = s.scalar(select(MealCheckRow.created_at).where(MealCheckRow.id == mid, MealCheckRow.patient_id == pid))
            if created is None:
                return False
            s.add(FeedbackRow(meal_check_id=mid, meal_check_created_at=created, patient_id=pid, answer=answer))
            return True
        return await self._run(q)

    async def save_red_flag(self, patient_id: str, categories: list[str]) -> None:
        pid = patient_uuid(patient_id)
        await self._run(lambda s: s.add(RedFlagRow(patient_id=pid, categories=list(categories))))

    # ------------------------------------------------------------------ diary

    async def save_diary(self, patient_id: str, entry: DiaryEntry) -> None:
        await self.save_diaries(patient_id, [entry])

    async def save_diaries(self, patient_id: str, entries: list[DiaryEntry]) -> None:
        """Save (or replace) many diary days in one transaction and one statement: a sample history is ~120 days,
        and one round trip per day would make seeding slow over the network."""
        if not entries:
            return
        pid = patient_uuid(patient_id)
        latest = {e.day: e for e in entries}  # the last entry for a day wins, as with one-by-one saves
        rows = [dict(patient_id=pid, day=e.day, entry=e.model_dump(mode="json"), completed_at=e.completed_at,
                     is_synthetic=e.is_synthetic) for e in latest.values()]
        stmt = insert(DiaryDayRow).values(rows)
        stmt = stmt.on_conflict_do_update(index_elements=[DiaryDayRow.patient_id, DiaryDayRow.day], set_={
            "entry": stmt.excluded.entry, "completed_at": stmt.excluded.completed_at,
            "is_synthetic": stmt.excluded.is_synthetic})

        def q(s: Session) -> None:
            s.execute(stmt)
            self._bump(s, pid)
        await self._run(q)

    async def get_diary(self, patient_id: str, day: date) -> DiaryEntry | None:
        pid = patient_uuid(patient_id)

        def q(s: Session) -> DiaryEntry | None:
            row = s.get(DiaryDayRow, (pid, day))
            return DiaryEntry.model_validate(row.entry) if row else None
        return await self._run(q)

    async def list_diary(self, patient_id: str) -> list[DiaryEntry]:
        pid = patient_uuid(patient_id)
        stmt = select(DiaryDayRow.entry).where(DiaryDayRow.patient_id == pid).order_by(DiaryDayRow.day)
        return await self._run(lambda s: [DiaryEntry.model_validate(e) for e in s.scalars(stmt)])

    async def pending_foods(self, patient_id: str, day: date) -> list[DiaryFood]:
        pid = patient_uuid(patient_id)

        def q(s: Session) -> list[DiaryFood]:
            row = s.get(PendingFoodsRow, (pid, day))
            return [DiaryFood.model_validate(f) for f in (row.foods if row else [])]
        return await self._run(q)

    async def add_pending_foods(self, patient_id: str, day: date, foods: list[DiaryFood]) -> None:
        pid = patient_uuid(patient_id)
        new = [f.model_dump(mode="json") for f in foods]

        def q(s: Session) -> None:
            row = s.get(PendingFoodsRow, (pid, day), with_for_update=True)
            if row is None:
                s.add(PendingFoodsRow(patient_id=pid, day=day, foods=new))
            else:
                row.foods = [*row.foods, *new]
        await self._run(q)

    async def clear_pending_foods(self, patient_id: str, day: date, ids: Collection[str]) -> None:
        """Drop these waiting foods; any other (added while the form was open) keeps waiting."""
        pid = patient_uuid(patient_id)

        def q(s: Session) -> None:
            row = s.get(PendingFoodsRow, (pid, day), with_for_update=True)
            if row is None:
                return
            left = [f for f in row.foods if f.get("id") not in ids]
            if left:
                row.foods = left
            else:
                s.delete(row)
        await self._run(q)

    # ------------------------------------------------------------------ stressful periods and flare decisions

    async def list_stress_periods(self, patient_id: str) -> list[StressPeriodOut]:
        pid = patient_uuid(patient_id)
        stmt = select(StressPeriodRow).where(StressPeriodRow.patient_id == pid).order_by(StressPeriodRow.start_day)
        return await self._run(lambda s: [StressPeriodOut(id=r.id, type=r.type, name=r.name, start=r.start_day,
                                                          end=r.end_day) for r in s.scalars(stmt)])

    async def add_stress_period(self, patient_id: str, period: StressPeriodOut) -> None:
        pid = patient_uuid(patient_id)
        values = dict(patient_id=pid, id=period.id, type=period.type, name=period.name, start_day=period.start,
                      end_day=period.end)
        stmt = insert(StressPeriodRow).values(**values)
        stmt = stmt.on_conflict_do_update(index_elements=[StressPeriodRow.patient_id, StressPeriodRow.id],
                                          set_={k: stmt.excluded[k] for k in ("type", "name", "start_day", "end_day")})

        def q(s: Session) -> None:
            s.execute(stmt)
            self._bump(s, pid)
        await self._run(q)

    async def delete_stress_period(self, patient_id: str, period_id: str) -> bool:
        pid = patient_uuid(patient_id)

        def q(s: Session) -> bool:
            gone = s.execute(delete(StressPeriodRow).where(StressPeriodRow.patient_id == pid,
                                                           StressPeriodRow.id == period_id)).rowcount
            self._bump(s, pid)
            return gone > 0
        return await self._run(q)

    async def period_decisions(self, patient_id: str) -> PeriodDecisions:
        pid = patient_uuid(patient_id)

        def q(s: Session) -> PeriodDecisions:
            row = s.get(PeriodDecisionsRow, pid)
            if row is None:
                return PeriodDecisions()
            manual = [ManualFlare(date.fromisoformat(m["start"]), date.fromisoformat(m["end"]) if m.get("end") else None)
                      for m in row.manual or []]
            return PeriodDecisions(set(row.confirmed or ()), set(row.rejected or ()), manual)
        return await self._run(q)

    async def save_period_decisions(self, patient_id: str, decisions: PeriodDecisions) -> None:
        pid = patient_uuid(patient_id)
        values = dict(patient_id=pid, confirmed=sorted(decisions.confirmed), rejected=sorted(decisions.rejected),
                      manual=[{"start": m.start.isoformat(), "end": m.end.isoformat() if m.end else None}
                              for m in decisions.manual])
        stmt = insert(PeriodDecisionsRow).values(**values)
        stmt = stmt.on_conflict_do_update(index_elements=[PeriodDecisionsRow.patient_id], set_={
            k: stmt.excluded[k] for k in ("confirmed", "rejected", "manual")})

        def q(s: Session) -> None:
            s.execute(stmt)
            self._bump(s, pid)
        await self._run(q)

    # ------------------------------------------------------------------ weight

    async def list_weights(self, patient_id: str) -> list[tuple[date, float]]:
        pid = patient_uuid(patient_id)
        stmt = select(WeightRow).where(WeightRow.patient_id == pid).order_by(WeightRow.day)
        return await self._run(lambda s: [(r.day, float(r.kg)) for r in s.scalars(stmt)])

    async def save_weight(self, patient_id: str, day: date, kg: float) -> None:
        await self.save_weights(patient_id, [(day, kg)])

    async def save_weights(self, patient_id: str, weigh_ins: list[tuple[date, float]]) -> None:
        """Save many weigh-ins in one statement; one per day, a later one for the same day replaces it."""
        if not weigh_ins:
            return
        pid = patient_uuid(patient_id)
        latest = dict(weigh_ins)
        stmt = insert(WeightRow).values([dict(patient_id=pid, day=d, kg=Decimal(str(round(kg, 1))))
                                         for d, kg in latest.items()])
        stmt = stmt.on_conflict_do_update(index_elements=[WeightRow.patient_id, WeightRow.day],
                                          set_={"kg": stmt.excluded.kg})
        await self._run(lambda s: s.execute(stmt))

    async def delete_weight(self, patient_id: str, day: date) -> bool:
        pid = patient_uuid(patient_id)
        return await self._run(lambda s: s.execute(
            delete(WeightRow).where(WeightRow.patient_id == pid, WeightRow.day == day)).rowcount > 0)

    # ------------------------------------------------------------------ medicines and doses

    async def list_medications(self, patient_id: str) -> list[MedicationOut]:
        pid = patient_uuid(patient_id)
        stmt = select(MedicineRow).where(MedicineRow.patient_id == pid).order_by(MedicineRow.position)
        return await self._run(lambda s: [MedicationOut(id=r.id, name=r.name, times=list(r.times),
                                                        every_days=r.every_days, start=r.start_day, note=r.note)
                                          for r in s.scalars(stmt)])

    async def save_medication(self, patient_id: str, med: MedicationOut) -> None:
        """Add a medicine at the end of the list, or replace it in place when editing."""
        pid = patient_uuid(patient_id)

        def q(s: Session) -> None:
            row = s.get(MedicineRow, (pid, med.id))
            if row is None:
                last = s.scalar(select(func.max(MedicineRow.position)).where(MedicineRow.patient_id == pid))
                row = MedicineRow(patient_id=pid, id=med.id, position=(last if last is not None else -1) + 1)
                s.add(row)
            row.name, row.times, row.every_days = med.name, list(med.times), med.every_days
            row.start_day, row.note = med.start, med.note
        await self._run(q)

    async def delete_medication(self, patient_id: str, medication_id: str) -> bool:
        pid = patient_uuid(patient_id)
        return await self._run(lambda s: s.execute(
            delete(MedicineRow).where(MedicineRow.patient_id == pid, MedicineRow.id == medication_id)).rowcount > 0)

    async def doses_taken(self, patient_id: str, day: date) -> set[tuple[str, str]]:
        pid = patient_uuid(patient_id)
        stmt = select(DoseTakenRow.medicine_id, DoseTakenRow.time).where(DoseTakenRow.patient_id == pid,
                                                                         DoseTakenRow.day == day)
        return await self._run(lambda s: {(m, t) for m, t in s.execute(stmt)})

    async def set_dose(self, patient_id: str, day: date, medication_id: str, time: str, taken: bool) -> None:
        pid = patient_uuid(patient_id)
        if taken:
            stmt: Any = insert(DoseTakenRow).values(patient_id=pid, day=day, medicine_id=medication_id,
                                                    time=time).on_conflict_do_nothing()
        else:
            stmt = delete(DoseTakenRow).where(DoseTakenRow.patient_id == pid, DoseTakenRow.day == day,
                                              DoseTakenRow.medicine_id == medication_id, DoseTakenRow.time == time)
        await self._run(lambda s: s.execute(stmt))

    # ------------------------------------------------------------------ appointments

    async def list_appointments(self, patient_id: str) -> list[AppointmentOut]:
        pid = patient_uuid(patient_id)
        stmt = select(AppointmentRow).where(AppointmentRow.patient_id == pid)

        def q(s: Session) -> list[AppointmentOut]:
            items = [AppointmentOut(id=r.id, kind=r.kind, date=r.day, time=r.time, note=r.note) for r in s.scalars(stmt)]
            return sorted(items, key=lambda a: (a.date, a.time or ""))
        return await self._run(q)

    async def add_appointment(self, patient_id: str, appointment: AppointmentOut) -> None:
        pid = patient_uuid(patient_id)
        await self._run(lambda s: s.add(AppointmentRow(patient_id=pid, id=appointment.id, kind=appointment.kind,
                                                       day=appointment.date, time=appointment.time,
                                                       note=appointment.note)))

    async def delete_appointment(self, patient_id: str, appointment_id: str) -> bool:
        pid = patient_uuid(patient_id)
        return await self._run(lambda s: s.execute(
            delete(AppointmentRow).where(AppointmentRow.patient_id == pid, AppointmentRow.id == appointment_id)).rowcount > 0)

    # ------------------------------------------------------------------ counts for /docs

    async def usage(self) -> dict[str, int]:
        tables = {"accounts": PatientRow, "meal_checks": MealCheckRow, "diary_days": DiaryDayRow,
                  "red_flag_escalations": RedFlagRow, "weigh_ins": WeightRow, "medicines": MedicineRow,
                  "appointments": AppointmentRow, "stressful_periods": StressPeriodRow}
        return await self._run(lambda s: {k: s.scalar(select(func.count()).select_from(t)) or 0 for k, t in tables.items()})

