"""Where the app keeps a person's records: the ``Store`` protocol, the in-memory ``MemoryStore`` (tests, local demos)
and ``PostgresStore`` (``pg_store.py``: Supabase Postgres through SQLAlchemy, decision AR25).

Every method is scoped by a patient id that comes from the verified sign-in, never from the request.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Collection, Protocol

from datetime import date

from happygut_engine import Component, Diagnosis, DiseaseState, ManualFlare, PersonalEvidence, Profile

from .care import AppointmentOut, MedicationOut
from .diary import DiaryEntry, DiaryFood, StressPeriodOut

if TYPE_CHECKING:
    from .sample_dates import SampleMove


class NotSupported(Exception):
    """This storage backend doesn't hold this data yet (the API answers 501)."""


@dataclass
class PeriodDecisions:
    confirmed: set[date] = field(default_factory=set)  # start dates of flares the user confirmed
    rejected: set[date] = field(default_factory=set)
    manual: list[ManualFlare] = field(default_factory=list)


@dataclass(frozen=True)
class Patient:
    id: str
    diagnosis: Diagnosis
    state: DiseaseState
    phenotypes: frozenset[str]
    language: str
    is_synthetic: bool = False
    display_name: str = ""
    reminder_time: str = "22:30"

    @property
    def profile(self) -> Profile:
        return Profile(diagnosis=self.diagnosis, state=self.state, phenotypes=self.phenotypes)


@dataclass
class MealCheckRecord:
    patient_id: str
    input_type: str  # photo | text
    input_text: str | None  # scrubbed
    dishes: list[dict]
    verdict: str
    risk: float
    confidence: float
    evidence_ids: list[str]
    explanation: dict
    engine_version: str
    model_versions: dict
    prompt_versions: dict
    is_synthetic: bool
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def public(self) -> dict:
        return {
            "id": self.id,
            "created_at": self.created_at.isoformat(),
            "input_type": self.input_type,
            "dishes": self.dishes,
            "verdict": self.verdict,
            "risk": self.risk,
            "confidence": self.confidence,
            "evidence_ids": self.evidence_ids,
            "explanation": self.explanation,
            "engine_version": self.engine_version,
            "is_synthetic": self.is_synthetic,
        }


class Store(Protocol):
    async def patient_for_user(self, user_id: str) -> Patient | None: ...
    async def all_patients(self) -> list[Patient]: ...
    async def personal_evidence(self, patient_id: str) -> dict[Component, PersonalEvidence]: ...
    async def save_meal_check(self, record: MealCheckRecord) -> None: ...
    async def update_meal_check(self, record: MealCheckRecord) -> None: ...  # judged again with confirmed ingredients
    async def get_meal_check(self, patient_id: str, meal_check_id: str) -> MealCheckRecord | None: ...
    async def save_feedback(self, patient_id: str, meal_check_id: str, answer: str) -> bool: ...
    async def save_red_flag(self, patient_id: str, categories: list[str]) -> None: ...
    # Spec 003: diary, stressful periods, period decisions
    async def update_patient(self, patient_id: str, language: str | None, reminder_time: str | None,
                             diagnosis: Diagnosis | None = None, phenotypes: frozenset[str] | None = None) -> Patient | None: ...
    async def list_meal_checks(self, patient_id: str, limit: int = 30) -> list[MealCheckRecord]: ...
    async def save_diary(self, patient_id: str, entry: DiaryEntry) -> None: ...
    async def save_diaries(self, patient_id: str, entries: list[DiaryEntry]) -> None: ...  # many days at once
    async def get_diary(self, patient_id: str, day: date) -> DiaryEntry | None: ...
    async def list_diary(self, patient_id: str) -> list[DiaryEntry]: ...
    async def pending_foods(self, patient_id: str, day: date) -> list[DiaryFood]: ...
    async def add_pending_foods(self, patient_id: str, day: date, foods: list[DiaryFood]) -> None: ...
    async def clear_pending_foods(self, patient_id: str, day: date, ids: Collection[str]) -> None: ...
    async def list_stress_periods(self, patient_id: str) -> list[StressPeriodOut]: ...
    async def add_stress_period(self, patient_id: str, period: StressPeriodOut) -> None: ...
    async def delete_stress_period(self, patient_id: str, period_id: str) -> bool: ...
    async def period_decisions(self, patient_id: str) -> PeriodDecisions: ...
    async def save_period_decisions(self, patient_id: str, decisions: PeriodDecisions) -> None: ...
    async def data_version(self, patient_id: str) -> int: ...
    async def list_weights(self, patient_id: str) -> list[tuple[date, float]]: ...
    async def save_weight(self, patient_id: str, day: date, kg: float) -> None: ...
    async def save_weights(self, patient_id: str, weigh_ins: list[tuple[date, float]]) -> None: ...  # many at once
    async def delete_weight(self, patient_id: str, day: date) -> bool: ...
    async def list_medications(self, patient_id: str) -> list[MedicationOut]: ...
    async def save_medication(self, patient_id: str, med: MedicationOut) -> None: ...
    async def delete_medication(self, patient_id: str, medication_id: str) -> bool: ...
    async def doses_taken(self, patient_id: str, day: date) -> set[tuple[str, str]]: ...
    async def set_dose(self, patient_id: str, day: date, medication_id: str, time: str, taken: bool) -> None: ...
    async def list_appointments(self, patient_id: str) -> list[AppointmentOut]: ...
    async def add_appointment(self, patient_id: str, appointment: AppointmentOut) -> None: ...
    async def delete_appointment(self, patient_id: str, appointment_id: str) -> bool: ...
    # Accounts and housekeeping
    async def add_patient(self, user_id: str, patient: Patient) -> None: ...
    async def reset_patient(self, patient_id: str, keep_account: bool = True) -> None: ...
    async def retime_meal_check(self, meal_check_id: str, created_at: datetime, input_type: str) -> None: ...
    async def apply_sample_move(self, patient_id: str, move: SampleMove) -> None: ...
    async def usage(self) -> dict[str, int] | None: ...


class MemoryStore:
    """For tests and local demos. Everything is lost when the process stops (``persistent`` is False)."""

    persistent = False

    def __init__(self):
        self.patients: dict[str, Patient] = {}  # by user id
        self.personal: dict[str, dict[Component, PersonalEvidence]] = {}
        self.meal_checks: dict[str, MealCheckRecord] = {}
        self.feedback: list[tuple[str, str, str]] = []
        self.red_flags: list[tuple[str, list[str]]] = []
        self.diary: dict[str, dict[date, DiaryEntry]] = {}
        self.pending: dict[str, dict[date, list[DiaryFood]]] = {}  # added from meal checks, waiting for the nightly diary
        self.stress_periods: dict[str, list[StressPeriodOut]] = {}
        self.decisions: dict[str, PeriodDecisions] = {}
        self.weights: dict[str, dict[date, float]] = {}
        self.medications: dict[str, dict[str, MedicationOut]] = {}  # patient → id → medicine (insertion order kept)
        self.doses: dict[str, dict[date, set[tuple[str, str]]]] = {}  # patient → day → {(medicine id, time)} taken
        self.appointments: dict[str, list[AppointmentOut]] = {}
        self.versions: dict[str, int] = {}

    def _bump(self, patient_id: str) -> None:
        self.versions[patient_id] = self.versions.get(patient_id, 0) + 1

    def clear_patient(self, patient_id: str) -> None:
        """Forget everything stored for one patient (used to restore a test account's sample records)."""
        for user_id in [u for u, p in self.patients.items() if p.id == patient_id]:
            del self.patients[user_id]
        for table in (self.personal, self.diary, self.pending, self.stress_periods, self.decisions, self.weights, self.medications,
                      self.doses, self.appointments):
            table.pop(patient_id, None)
        self.meal_checks = {k: r for k, r in self.meal_checks.items() if r.patient_id != patient_id}
        self.feedback = [f for f in self.feedback if f[0] != patient_id]
        self.red_flags = [f for f in self.red_flags if f[0] != patient_id]
        self._bump(patient_id)  # never reuse a version number: caches keyed on it must miss

    async def add_patient(self, user_id: str, patient: Patient) -> None:
        self.patients[user_id] = patient
        self._bump(patient.id)

    async def reset_patient(self, patient_id: str, keep_account: bool = True) -> None:
        """Delete one patient's records; with keep_account the profile stays so they can sign in again."""
        users = [(u, p) for u, p in self.patients.items() if p.id == patient_id]
        self.clear_patient(patient_id)
        if keep_account:
            self.patients.update(users)

    async def retime_meal_check(self, meal_check_id: str, created_at: datetime, input_type: str) -> None:
        record = self.meal_checks[meal_check_id]
        record.created_at, record.input_type = created_at, input_type

    async def apply_sample_move(self, patient_id: str, move: SampleMove) -> None:
        days = self.diary.setdefault(patient_id, {})
        for day, completed in move.old_days:
            if day in days and days[day].completed_at == completed:
                del days[day]
        for e in move.entries:
            days.setdefault(e.day, e)
        for table, moved in ((self.stress_periods, move.periods), (self.appointments, move.appointments)):
            new = {x.id: x for x in moved}
            table[patient_id] = [new.get(x.id, x) for x in table.get(patient_id, [])]
        self.medications.setdefault(patient_id, {}).update({m.id: m for m in move.medicines})
        weights = self.weights.setdefault(patient_id, {})
        for day in move.old_weights:
            weights.pop(day, None)
        for day, kg in move.weights:
            weights.setdefault(day, kg)
        for check_id, at in move.checks:
            self.meal_checks[check_id].created_at = at
        for day, medicine_id, time in move.doses:
            self.doses.setdefault(patient_id, {}).setdefault(day, set()).add((medicine_id, time))
        self.decisions[patient_id] = move.decisions
        self._bump(patient_id)

    async def usage(self) -> dict[str, int] | None:
        from .docs import usage

        return usage(self)

    async def patient_for_user(self, user_id: str) -> Patient | None:
        return self.patients.get(user_id)

    async def all_patients(self) -> list[Patient]:
        return list(self.patients.values())

    async def personal_evidence(self, patient_id: str) -> dict[Component, PersonalEvidence]:
        return self.personal.get(patient_id, {})

    async def save_meal_check(self, record: MealCheckRecord) -> None:
        self.meal_checks[record.id] = record

    async def update_meal_check(self, record: MealCheckRecord) -> None:
        self.meal_checks[record.id] = record

    async def get_meal_check(self, patient_id: str, meal_check_id: str) -> MealCheckRecord | None:
        r = self.meal_checks.get(meal_check_id)
        return r if r is not None and r.patient_id == patient_id else None

    async def save_feedback(self, patient_id: str, meal_check_id: str, answer: str) -> bool:
        if await self.get_meal_check(patient_id, meal_check_id) is None:
            return False
        self.feedback.append((patient_id, meal_check_id, answer))
        return True

    async def save_red_flag(self, patient_id: str, categories: list[str]) -> None:
        self.red_flags.append((patient_id, categories))

    async def update_patient(self, patient_id: str, language: str | None, reminder_time: str | None,
                             diagnosis: Diagnosis | None = None, phenotypes: frozenset[str] | None = None) -> Patient | None:
        from dataclasses import replace

        for user_id, p in self.patients.items():
            if p.id == patient_id:
                self.patients[user_id] = replace(
                    p, language=language or p.language, reminder_time=reminder_time or p.reminder_time,
                    diagnosis=diagnosis or p.diagnosis, phenotypes=p.phenotypes if phenotypes is None else phenotypes)
                self._bump(patient_id)
                return self.patients[user_id]
        return None

    async def list_meal_checks(self, patient_id: str, limit: int = 30) -> list[MealCheckRecord]:
        mine = [r for r in self.meal_checks.values() if r.patient_id == patient_id]
        return sorted(mine, key=lambda r: r.created_at, reverse=True)[:limit]

    async def save_diary(self, patient_id: str, entry: DiaryEntry) -> None:
        self.diary.setdefault(patient_id, {})[entry.day] = entry
        self._bump(patient_id)

    async def save_diaries(self, patient_id: str, entries: list[DiaryEntry]) -> None:
        for entry in entries:
            self.diary.setdefault(patient_id, {})[entry.day] = entry
        self._bump(patient_id)

    async def get_diary(self, patient_id: str, day: date) -> DiaryEntry | None:
        return self.diary.get(patient_id, {}).get(day)

    async def list_diary(self, patient_id: str) -> list[DiaryEntry]:
        return [e for _, e in sorted(self.diary.get(patient_id, {}).items())]

    async def pending_foods(self, patient_id: str, day: date) -> list[DiaryFood]:
        return list(self.pending.get(patient_id, {}).get(day, []))

    async def add_pending_foods(self, patient_id: str, day: date, foods: list[DiaryFood]) -> None:
        self.pending.setdefault(patient_id, {}).setdefault(day, []).extend(foods)

    async def clear_pending_foods(self, patient_id: str, day: date, ids: Collection[str]) -> None:
        days = self.pending.get(patient_id, {})
        days[day] = [f for f in days.get(day, []) if f.id not in ids]
        if not days[day]:
            del days[day]

    async def list_stress_periods(self, patient_id: str) -> list[StressPeriodOut]:
        return sorted(self.stress_periods.get(patient_id, []), key=lambda p: p.start)

    async def add_stress_period(self, patient_id: str, period: StressPeriodOut) -> None:
        self.stress_periods.setdefault(patient_id, []).append(period)
        self._bump(patient_id)

    async def delete_stress_period(self, patient_id: str, period_id: str) -> bool:
        periods = self.stress_periods.get(patient_id, [])
        kept = [p for p in periods if p.id != period_id]
        self.stress_periods[patient_id] = kept
        self._bump(patient_id)
        return len(kept) != len(periods)

    async def period_decisions(self, patient_id: str) -> PeriodDecisions:
        return self.decisions.setdefault(patient_id, PeriodDecisions())

    async def save_period_decisions(self, patient_id: str, decisions: PeriodDecisions) -> None:
        self.decisions[patient_id] = decisions
        self._bump(patient_id)

    async def data_version(self, patient_id: str) -> int:
        return self.versions.get(patient_id, 0)

    async def list_weights(self, patient_id: str) -> list[tuple[date, float]]:
        return sorted(self.weights.get(patient_id, {}).items())

    async def save_weight(self, patient_id: str, day: date, kg: float) -> None:
        self.weights.setdefault(patient_id, {})[day] = kg  # one weigh-in per day; a second one replaces it

    async def save_weights(self, patient_id: str, weigh_ins: list[tuple[date, float]]) -> None:
        for day, kg in weigh_ins:
            await self.save_weight(patient_id, day, kg)

    async def delete_weight(self, patient_id: str, day: date) -> bool:
        return self.weights.get(patient_id, {}).pop(day, None) is not None

    async def list_medications(self, patient_id: str) -> list[MedicationOut]:
        return list(self.medications.get(patient_id, {}).values())

    async def save_medication(self, patient_id: str, med: MedicationOut) -> None:
        self.medications.setdefault(patient_id, {})[med.id] = med  # add, or replace when editing

    async def delete_medication(self, patient_id: str, medication_id: str) -> bool:
        return self.medications.get(patient_id, {}).pop(medication_id, None) is not None

    async def doses_taken(self, patient_id: str, day: date) -> set[tuple[str, str]]:
        return set(self.doses.get(patient_id, {}).get(day, set()))

    async def set_dose(self, patient_id: str, day: date, medication_id: str, time: str, taken: bool) -> None:
        marks = self.doses.setdefault(patient_id, {}).setdefault(day, set())
        if taken:
            marks.add((medication_id, time))
        else:
            marks.discard((medication_id, time))

    async def list_appointments(self, patient_id: str) -> list[AppointmentOut]:
        return sorted(self.appointments.get(patient_id, []), key=lambda a: (a.date, a.time or ""))

    async def add_appointment(self, patient_id: str, appointment: AppointmentOut) -> None:
        self.appointments.setdefault(patient_id, []).append(appointment)

    async def delete_appointment(self, patient_id: str, appointment_id: str) -> bool:
        items = self.appointments.get(patient_id, [])
        kept = [a for a in items if a.id != appointment_id]
        self.appointments[patient_id] = kept
        return len(kept) != len(items)


# Postgres storage lives in its own module (SQLAlchemy models in db.py); re-exported here for existing imports.
from .pg_store import PostgresStore  # noqa: E402, F401
