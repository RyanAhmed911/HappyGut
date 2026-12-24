"""Keep the sample accounts current (improvement plan A5).

A sample history ends the day before it was created. In Postgres an account keeps its records across restarts, so
without this the diary falls further behind every day: the exam reminder passes, the flare looks old, the risk drops.

Once a day the sample records move forward so the history ends yesterday again. Whatever a person entered stays on its
own day, and wins where a moved sample record would land on the same day. Every new date is absolute (worked out from
the day the sample was created), so running it twice, or in two processes at once, changes nothing the second time.

How a sample record is told apart from a person's, without any extra column:
- diary days: completed at exactly 22:40:00 on their own day (a person's save has microseconds), with no food added
  from a person's own meal check;
- meal checks: made at exactly 13:20:00 or 20:20:00;
- periods, medicines, appointments: the ids the seeding gives them, still on the date it gave them;
- weigh-ins: the same day and weight as the fixed sample.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from datetime import time as clock

from .care import AppointmentOut, MedicationOut, doses_for
from .diary import DiaryEntry, StressPeriodOut
from .store import PeriodDecisions, Store

log = logging.getLogger("happygut.api")

DIARY_AT = clock(22, 40)
CHECK_MINUTE = 20
CHECK_HOURS = {"noon": 13, "evening": 20}


@dataclass(frozen=True)
class SampleShape:
    """Where the seeding puts each record, as days from the day it runs (negative: before)."""

    periods: dict[str, tuple[int, int]]  # id -> (start, end)
    medicines: dict[str, int]  # id -> start
    appointments: dict[str, int]  # id -> date
    weights: dict[int, float]  # day -> kg


@dataclass
class SampleMove:
    """New places for one account's sample records. All dates are absolute."""

    old_days: list[tuple[date, datetime]] = field(default_factory=list)  # (day, completed at) of the days that leave
    entries: list[DiaryEntry] = field(default_factory=list)
    periods: list[StressPeriodOut] = field(default_factory=list)
    medicines: list[MedicationOut] = field(default_factory=list)
    appointments: list[AppointmentOut] = field(default_factory=list)
    old_weights: list[date] = field(default_factory=list)
    weights: list[tuple[date, float]] = field(default_factory=list)
    checks: list[tuple[str, datetime]] = field(default_factory=list)  # (meal check id, new time)
    doses: list[tuple[date, str, str]] = field(default_factory=list)  # (day, medicine id, time)
    decisions: PeriodDecisions = field(default_factory=PeriodDecisions)


def seeded_on(shape: SampleShape, periods: list[StressPeriodOut], medicines: list[MedicationOut],
              appointments: list[AppointmentOut]) -> date | None:
    """The day the sample was created (or last moved to), read back from its own records. None: nothing left to tell."""
    for p in periods:
        if p.id in shape.periods:
            return p.start - timedelta(days=shape.periods[p.id][0])
    for a in appointments:
        if a.id in shape.appointments:
            return a.date - timedelta(days=shape.appointments[a.id])
    for m in medicines:
        if m.id in shape.medicines:
            return m.start - timedelta(days=shape.medicines[m.id])
    return None


async def plan_move(store: Store, patient_id: str, shape: SampleShape, today: date, tz) -> SampleMove | None:
    """What has to move so the sample ends yesterday again; None when it already does."""
    periods = await store.list_stress_periods(patient_id)
    medicines = await store.list_medications(patient_id)
    appointments = await store.list_appointments(patient_id)
    since = seeded_on(shape, periods, medicines, appointments)
    if since is None or since >= today:
        return None
    by = today - since
    move = SampleMove()

    checks = [c for c in await store.list_meal_checks(patient_id, limit=1000) if _sample_check(c.created_at.astimezone(tz), since)]
    move.checks = [(c.id, c.created_at + by) for c in checks]
    sample_checks = {c.id for c in checks}

    entries = await store.list_diary(patient_id)
    sample = [e for e in entries if e.day < since and _sample_day(e, tz, sample_checks)]
    kept = {e.day for e in entries} - {e.day for e in sample}
    move.old_days = [(e.day, e.completed_at) for e in sample]
    move.entries = [e.model_copy(update={"day": e.day + by, "completed_at": e.completed_at + by})
                    for e in sample if e.day + by not in kept]

    def day(offset: int) -> date:
        return since + timedelta(days=offset)

    move.periods = [p.model_copy(update={"start": p.start + by, "end": p.end + by}) for p in periods
                    if p.id in shape.periods and (p.start, p.end) == tuple(map(day, shape.periods[p.id]))]
    move.medicines = [m.model_copy(update={"start": m.start + by}) for m in medicines
                      if m.id in shape.medicines and m.start == day(shape.medicines[m.id])]
    move.appointments = [a.model_copy(update={"date": a.date + by}) for a in appointments
                         if a.id in shape.appointments and a.date == day(shape.appointments[a.id])]

    weights = dict(await store.list_weights(patient_id))
    old = {d: kg for offset, kg in shape.weights.items() if weights.get(d := day(offset)) == kg}
    own = set(weights) - set(old)
    move.old_weights = sorted(old)
    move.weights = [(d + by, kg) for d, kg in sorted(old.items()) if d + by not in own]

    # The seeding ticks the last two days' doses where the diary says "taken": the same for the days that are now last.
    schedule = {m.id: m for m in medicines} | {m.id: m for m in move.medicines}
    for e in move.entries:
        if e.medication == "taken" and today - timedelta(days=2) <= e.day < today:
            move.doses += [(e.day, d["medication_id"], d["time"]) for d in doses_for(list(schedule.values()), e.day, set())]

    # Answers about a flare in the sample history follow it. Flares the person marked themselves stay.
    decisions = await store.period_decisions(patient_id)

    def follow(days: set[date]) -> set[date]:
        return {d + by if d < since else d for d in days}

    move.decisions = replace(decisions, confirmed=follow(decisions.confirmed), rejected=follow(decisions.rejected))
    return move


def _sample_day(e: DiaryEntry, tz, sample_checks: set[str]) -> bool:
    done = e.completed_at.astimezone(tz)
    return done.date() == e.day and done.time() == DIARY_AT and all(
        f.source != "meal_check" or f.meal_check_id in sample_checks for f in e.foods)


def _sample_check(at: datetime, since: date) -> bool:
    return at.date() < since and at.time() in {clock(h, CHECK_MINUTE) for h in CHECK_HOURS.values()}


async def move_sample(store: Store, patient_id: str, shape: SampleShape, today: date, tz) -> bool:
    """Move one account's sample records. True when something moved."""
    move = await plan_move(store, patient_id, shape, today, tz)
    if move is None:
        return False
    await store.apply_sample_move(patient_id, move)
    log.info("sample account %s moved forward: %d diary days, now up to %s", patient_id, len(move.entries),
             max((e.day for e in move.entries), default=None))
    return True
