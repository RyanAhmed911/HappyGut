"""PostgresStore against real Postgres: the same behaviour as MemoryStore, the ORM models match the migrations, and
the app keeps what people enter across a restart.

Postgres here is PGlite (Postgres compiled to WebAssembly) with every migration in ``supabase/migrations`` applied,
served over the wire protocol by ``supabase/tests/serve.mjs``, so no Docker or server install is needed. The tests
skip when Node or ``npm ci`` in ``supabase/tests`` is missing.
"""

from __future__ import annotations

import asyncio
import os
import secrets
import shutil
import socket
import subprocess
import time
import uuid
from dataclasses import replace
from zoneinfo import ZoneInfo
from datetime import date, datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from conftest import FIXTURE_SEEDS
from happygut_api.agents import Unavailable
from happygut_api.care import AppointmentOut, MedicationOut
from happygut_api.db import Base
from happygut_api.demo import PERSONAS, DemoVerifier, TestAccounts, _config, _shape, build_menu, seed_persona
from happygut_api.diary import DiaryEntry, DiaryFood, IndexOut, StressPeriodOut
from happygut_api.flow import MealCheckFlow
from happygut_api.insights import Insights
from happygut_api.knowledge import MemoryKnowledge
from happygut_api.main import Services, create_app
from happygut_api.pg_store import PostgresStore, patient_uuid
from happygut_api.pii import Scrubber
from happygut_api.sample_dates import move_sample
from happygut_api.settings import REPO_ROOT, Settings
from happygut_api.store import MealCheckRecord, MemoryStore, Patient, PeriodDecisions
from happygut_engine import Diagnosis, DiseaseState, ManualFlare

SERVE = REPO_ROOT / "supabase" / "tests" / "serve.mjs"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def pg_url():
    node = shutil.which("node")
    if not node or not (SERVE.parent / "node_modules" / "@electric-sql" / "pglite-socket").exists():
        if os.environ.get("HAPPYGUT_REQUIRE_PG"):  # CI sets this, so a broken setup fails instead of skipping
            raise RuntimeError("Postgres store tests need Node and `npm ci` in supabase/tests")
        pytest.skip("needs Node and `npm ci` in supabase/tests (PGlite)")
    port = _free_port()
    proc = subprocess.Popen([node, str(SERVE), str(port)], cwd=SERVE.parent, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    url = f"postgresql://postgres:postgres@127.0.0.1:{port}/postgres"
    deadline = time.monotonic() + 120
    while True:
        try:
            with psycopg.connect(url, connect_timeout=5, prepare_threshold=None) as c:
                c.execute("select 1 from core.diary_days limit 1")
            break
        except psycopg.Error:
            if proc.poll() is not None or time.monotonic() > deadline:
                proc.kill()
                raise RuntimeError("PGlite server didn't start (supabase/tests/serve.mjs)") from None
            time.sleep(0.5)
    yield url
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(params=["memory", "postgres"])
def any_store(request):
    if request.param == "memory":
        yield MemoryStore()
        return
    store = PostgresStore(request.getfixturevalue("pg_url"))
    yield store
    store.engine.dispose()


def run(coro):
    return asyncio.run(coro)


async def new_patient(store, *, user_id: str | None = None, patient_id: str | None = None, name: str = "") -> Patient:
    patient = Patient(patient_id or f"patient-{uuid.uuid4().hex[:8]}", Diagnosis.CD, DiseaseState.REMISSION,
                      frozenset({"stricturing"}), "bn", is_synthetic=True, display_name=name)
    await store.add_patient(user_id or f"account-{uuid.uuid4().hex[:8]}", patient)
    return patient


def diary_entry(day: date, pain: int = 1) -> DiaryEntry:
    return DiaryEntry(day=day, completed_at=datetime(day.year, day.month, day.day, 22, 40, tzinfo=timezone.utc),
                      index=IndexOut(name="HBI", score=3, parts={"pain": pain}), pain=pain,
                      foods=[DiaryFood(name="kacchi biryani", dish_id="dish.kacchi_biryani", time_of_day="evening")],
                      is_synthetic=True)


# ---------------------------------------------------------------- the same behaviour in both stores

def test_accounts_profiles_and_versions(any_store):
    async def go():
        key = f"account-{uuid.uuid4().hex[:8]}"
        p = await new_patient(any_store, user_id=key, name="Nusrat")
        found = await any_store.patient_for_user(key)
        assert found == p and found.display_name == "Nusrat" and found.phenotypes == frozenset({"stricturing"})
        assert await any_store.patient_for_user("account-nobody") is None
        v0 = await any_store.data_version(p.id)
        updated = await any_store.update_patient(p.id, "en", "21:00", Diagnosis.UC, frozenset())
        assert (updated.language, updated.reminder_time, updated.diagnosis, updated.phenotypes) == ("en", "21:00", Diagnosis.UC, frozenset())
        assert await any_store.data_version(p.id) > v0
        assert await any_store.update_patient("patient-missing", "en", None) is None
        assert p.id in {x.id for x in await any_store.all_patients()}
        supabase_user = str(uuid.uuid4())  # a Supabase Auth user id works too (in Postgres it must exist in auth.users)
        if isinstance(any_store, PostgresStore):
            with any_store.engine.begin() as conn:
                conn.exec_driver_sql("insert into auth.users (id) values (%s)", (supabase_user,))
        q = await new_patient(any_store, user_id=supabase_user)
        assert (await any_store.patient_for_user(supabase_user)).id == q.id
    run(go())


def test_diary_and_pending_foods(any_store):
    async def go():
        p, other = await new_patient(any_store), await new_patient(any_store)
        d1, d2 = date(2026, 12, 1), date(2026, 12, 2)
        v0 = await any_store.data_version(p.id)
        await any_store.save_diary(p.id, diary_entry(d2, pain=2))
        await any_store.save_diary(p.id, diary_entry(d1))
        latest = diary_entry(d2, pain=3)
        await any_store.save_diary(p.id, latest)  # a second save replaces the day
        assert await any_store.data_version(p.id) > v0
        assert [e.day for e in await any_store.list_diary(p.id)] == [d1, d2]
        got = await any_store.get_diary(p.id, d2)
        assert got == latest and got.foods[0].dish_id == "dish.kacchi_biryani"
        assert await any_store.get_diary(other.id, d2) is None and await any_store.list_diary(other.id) == []
        food = DiaryFood(name="fuchka", time_of_day="noon", source="meal_check", meal_check_id=str(uuid.uuid4()))
        await any_store.add_pending_foods(p.id, d2, [food])
        await any_store.add_pending_foods(p.id, d2, [DiaryFood(name="tea")])
        assert [f.name for f in await any_store.pending_foods(p.id, d2)] == ["fuchka", "tea"]
        tea = (await any_store.pending_foods(p.id, d2))[1]
        await any_store.clear_pending_foods(p.id, d2, [food.id])
        assert await any_store.pending_foods(p.id, d2) == [tea]  # added while the form was open: it keeps waiting
        await any_store.clear_pending_foods(p.id, d2, [tea.id])
        assert await any_store.pending_foods(p.id, d2) == []
    run(go())


def test_periods_and_decisions(any_store):
    async def go():
        p = await new_patient(any_store)
        later = StressPeriodOut(id="exam-2", type="exam", name="Finals", start=date(2026, 12, 10), end=date(2026, 12, 20))
        sooner = StressPeriodOut(id="work-1", type="work", name="Deadline", start=date(2026, 11, 1), end=date(2026, 11, 3))
        await any_store.add_stress_period(p.id, later)
        await any_store.add_stress_period(p.id, sooner)
        assert [x.id for x in await any_store.list_stress_periods(p.id)] == ["work-1", "exam-2"]
        assert await any_store.delete_stress_period(p.id, "work-1") and not await any_store.delete_stress_period(p.id, "work-1")
        assert await any_store.period_decisions(p.id) == PeriodDecisions()
        decisions = PeriodDecisions({date(2026, 10, 1)}, {date(2026, 9, 1)}, [ManualFlare(date(2026, 11, 2)),
                                                                            ManualFlare(date(2026, 8, 1), date(2026, 8, 9))])
        await any_store.save_period_decisions(p.id, decisions)
        assert await any_store.period_decisions(p.id) == decisions
    run(go())


def test_weights_medicines_doses_and_appointments(any_store):
    async def go():
        p = await new_patient(any_store)
        await any_store.save_weight(p.id, date(2026, 12, 2), 61.4)
        await any_store.save_weight(p.id, date(2026, 12, 1), 61.9)
        await any_store.save_weight(p.id, date(2026, 12, 2), 61.2)  # one weigh-in a day
        assert await any_store.list_weights(p.id) == [(date(2026, 12, 1), 61.9), (date(2026, 12, 2), 61.2)]
        assert await any_store.delete_weight(p.id, date(2026, 12, 1)) and not await any_store.delete_weight(p.id, date(2026, 12, 1))

        mesa = MedicationOut(id="m-mesa", name="Mesalazine", times=["08:00", "20:00"], start=date(2026, 11, 1))
        aza = MedicationOut(id="m-aza", name="Azathioprine", times=["20:00"], every_days=7, start=date(2026, 11, 5), note="with food")
        await any_store.save_medication(p.id, mesa)
        await any_store.save_medication(p.id, aza)
        await any_store.save_medication(p.id, mesa.model_copy(update={"times": ["09:00"]}))  # edit keeps its place
        assert [(m.id, m.times) for m in await any_store.list_medications(p.id)] == [("m-mesa", ["09:00"]), ("m-aza", ["20:00"])]
        assert (await any_store.list_medications(p.id))[1] == aza
        day = date(2026, 12, 2)
        await any_store.set_dose(p.id, day, "m-aza", "20:00", True)
        await any_store.set_dose(p.id, day, "m-aza", "20:00", True)  # ticking twice is fine
        await any_store.set_dose(p.id, day, "m-mesa", "09:00", True)
        await any_store.set_dose(p.id, day, "m-mesa", "09:00", False)
        assert await any_store.doses_taken(p.id, day) == {("m-aza", "20:00")}
        assert await any_store.delete_medication(p.id, "m-aza") and not await any_store.delete_medication(p.id, "m-aza")

        visit = AppointmentOut(id="a2", kind="doctor_visit", date=date(2026, 12, 20), time="10:30")
        blood = AppointmentOut(id="a1", kind="blood_test", date=date(2026, 12, 20), note="fasting")
        await any_store.add_appointment(p.id, visit)
        await any_store.add_appointment(p.id, blood)
        assert await any_store.list_appointments(p.id) == [blood, visit]  # by date, then time
        assert await any_store.delete_appointment(p.id, "a1") and not await any_store.delete_appointment(p.id, "a1")
    run(go())


def test_meal_checks_feedback_red_flags_and_reset(any_store):
    async def go():
        p, other = await new_patient(any_store), await new_patient(any_store)
        record = MealCheckRecord(patient_id=p.id, input_type="text", input_text="kacchi biryani",
                                 dishes=[{"dish_id": "dish.kacchi_biryani"}], verdict="likely_trigger", risk=0.8125,
                                 confidence=0.7, evidence_ids=["RC-FAT-1"], explanation={"summary": "High fat."},
                                 engine_version="engine-v0.2", model_versions={"explain": "m"},
                                 prompt_versions={"explain": "meal-explanation@v3"}, is_synthetic=True)
        await any_store.save_meal_check(record)
        got = await any_store.get_meal_check(p.id, record.id)
        assert got.public() == record.public()
        assert await any_store.get_meal_check(other.id, record.id) is None  # another person's meal check
        assert await any_store.get_meal_check(p.id, "not-a-uuid") is None
        earlier = datetime(2026, 12, 1, 13, 20, tzinfo=timezone.utc)
        await any_store.retime_meal_check(record.id, earlier, "photo")
        moved = (await any_store.list_meal_checks(p.id))[0]
        assert (moved.created_at, moved.input_type) == (earlier, "photo")
        again = replace(moved, verdict="caution", risk=0.5, dishes=[{"dish_id": None, "estimate": {"confirmed": True}}],
                        explanation={"summary": "Judged again."})
        await any_store.update_meal_check(again)  # confirmed ingredients: the same check, judged again
        assert (await any_store.get_meal_check(p.id, record.id)).public() == again.public()
        await any_store.update_meal_check(replace(again, patient_id=p.id, verdict="likely_trigger"))
        assert [m.verdict for m in await any_store.list_meal_checks(p.id)] == ["likely_trigger"]
        assert await any_store.save_feedback(p.id, record.id, "right")
        assert not await any_store.save_feedback(other.id, record.id, "wrong")
        await any_store.save_red_flag(p.id, ["heavy_bleeding"])
        await any_store.save_diary(p.id, diary_entry(date(2026, 12, 1)))
        await any_store.save_weight(p.id, date(2026, 12, 1), 60.0)
        v = await any_store.data_version(p.id)

        await any_store.reset_patient(p.id, keep_account=True)  # "delete my data": the account stays
        assert await any_store.list_meal_checks(p.id) == [] and await any_store.list_diary(p.id) == []
        assert await any_store.list_weights(p.id) == [] and await any_store.data_version(p.id) > v
        assert (await any_store.all_patients()) and p.id in {x.id for x in await any_store.all_patients()}
        usage = await any_store.usage()
        assert usage["accounts"] >= 2 and set(usage) >= {"meal_checks", "diary_days", "weigh_ins", "medicines"}
    run(go())


def test_batch_saves_match_one_by_one(any_store):
    """Seeding saves a sample history in batches (one transaction in Postgres); the result is the same."""
    async def go():
        p = await new_patient(any_store)
        days = [date(2026, 11, 1) + timedelta(days=i) for i in range(40)]
        entries = [diary_entry(d, pain=i % 4) for i, d in enumerate(days)]
        again = diary_entry(days[0], pain=3)
        v0 = await any_store.data_version(p.id)
        await any_store.save_diaries(p.id, [*entries, again])  # a repeated day: the later entry wins
        await any_store.save_diaries(p.id, [])  # nothing to do
        assert await any_store.data_version(p.id) > v0
        stored = await any_store.list_diary(p.id)
        assert [e.day for e in stored] == days and stored[0] == again and stored[1:] == entries[1:]
        await any_store.save_weights(p.id, [(days[0], 60.04), (days[7], 59.6), (days[0], 60.2)])
        await any_store.save_weights(p.id, [])
        assert await any_store.list_weights(p.id) == [(days[0], 60.2), (days[7], 59.6)]
    run(go())


# ---------------------------------------------------------------- the ORM models match the migrated schema

PG_TYPES = {"UUID": "uuid", "TEXT": "text", "JSONB": "jsonb", "DATE": "date", "BOOLEAN": "bool",
            "BIGINTEGER": "int8", "INTEGER": "int4", "SMALLINTEGER": "int2"}  # SQLAlchemy type -> Postgres udt name


def test_orm_models_match_the_migrations(pg_url):
    with psycopg.connect(pg_url, prepare_threshold=None) as c:
        rows = c.execute("""select table_schema, table_name, column_name, data_type, udt_name
                            from information_schema.columns where table_schema in ('core', 'events')""").fetchall()
    db = {(s, t, col): (dt, udt) for s, t, col, dt, udt in rows}
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            key = (table.schema, table.name, column.name)
            assert key in db, f"{table.schema}.{table.name}.{column.name} is mapped but not in the migrations"
            data_type, udt = db[key]
            sa = type(column.type).__name__.upper()
            if sa == "ARRAY":
                assert data_type == "ARRAY", key
            elif sa == "NUMERIC":
                assert data_type == "numeric", key
            elif sa == "DATETIME":
                assert data_type == "timestamp with time zone", key
            else:
                assert udt == PG_TYPES[sa], (key, sa, udt)


def test_test_account_ids_map_to_stable_uuids():
    assert patient_uuid("patient-nusrat") == patient_uuid("patient-nusrat") != patient_uuid("patient-rafi")
    some = str(uuid.uuid4())
    assert str(patient_uuid(some)) == some


# ---------------------------------------------------------------- the whole app on Postgres, across a restart

def _app(pg_url: str, passwords: dict[str, str]) -> tuple[TestClient, Services]:
    knowledge = MemoryKnowledge.from_seeds(FIXTURE_SEEDS)
    store = PostgresStore(pg_url)
    verifier = DemoVerifier("x" * 40)
    flow = MealCheckFlow(knowledge, Unavailable(), Unavailable(), Scrubber(), store)
    settings = Settings(_env_file=None, seeds_dir=FIXTURE_SEEDS, demo_mode=True, storage="postgres", supabase_db_url=pg_url)
    services = Services(settings, knowledge, store, verifier, flow, demo=verifier, accounts=TestAccounts(dict(passwords)),
                        models={"perception": False, "explanation": False})
    return TestClient(create_app(services)), services


def test_the_app_keeps_records_across_a_restart(pg_url):
    """Seeding three sample accounts into Postgres, then a restart that must not re-seed them."""
    passwords = {name: secrets.token_urlsafe(12) for name in ("nusrat", "rafi", "ayesha")}
    login = {"email": "nusrat@happygut.test", "password": passwords["nusrat"]}
    with _app(pg_url, passwords)[0] as c:  # first start: the sample accounts are seeded into Postgres
        headers = {"Authorization": f"Bearer {c.post('/v1/auth/login', json=login).json()['token']}"}
        me = c.get("/v1/me", headers=headers).json()
        assert me["display_name"] == "Nusrat" and me["is_synthetic"]
        listing = c.get("/v1/diary/days", headers=headers).json()
        days, today = len(listing["days"]), date.fromisoformat(listing["today"])
        assert days > 30
        assert c.get("/v1/insights/patterns?scope=all", headers=headers).status_code == 200
        assert c.put(f"/v1/weights/{today.isoformat()}", json={"kg": 58.4}, headers=headers).status_code == 200

    with _app(pg_url, passwords)[0] as c:  # second start: nothing is re-seeded, the new weigh-in is still there
        headers = {"Authorization": f"Bearer {c.post('/v1/auth/login', json=login).json()['token']}"}
        assert len(c.get("/v1/diary/days", headers=headers).json()["days"]) == days
        weights = c.get("/v1/weights", headers=headers).json()
        assert any(w["date"] == today.isoformat() and w["kg"] == 58.4 for w in weights["entries"])
        assert c.get("/v1/insights/story", headers=headers).status_code == 200  # the hidden truth was rebuilt
        assert c.post("/v1/account/restore", headers=headers).status_code == 200  # back to the sample records
        weights = c.get("/v1/weights", headers=headers).json()
        assert not any(w["date"] == today.isoformat() and w["kg"] == 58.4 for w in weights["entries"])
        assert c.delete("/v1/me/data", headers=headers).status_code == 204  # delete my data works on Postgres
        assert c.get("/v1/diary/days", headers=headers).json()["days"] == []
        assert c.get("/v1/me", headers=headers).status_code == 200  # the account stays


# ---------------------------------------------------------------- sample accounts stay current (improvement plan A5)

class _Clock(Insights):
    """Insights on a chosen day."""

    at = datetime(2026, 12, 15, 9, 0, tzinfo=ZoneInfo("Asia/Dhaka"))

    def now(self) -> datetime:
        return self.at


@pytest.mark.parametrize("key", ["nusrat", "rafi"])
def test_sample_records_move_forward_and_a_persons_own_stay(any_store, key):
    knowledge = MemoryKnowledge.from_seeds(REPO_ROOT / "data" / "seeds")
    persona = next(p for p in PERSONAS if p.key == key)
    persona = replace(persona, key=f"{key}-{uuid.uuid4().hex[:8]}")  # an account of its own in the shared database

    async def snapshot(store, insights):
        pid = persona.patient_id
        return {
            "diary": [(e.day, e.index.score, e.medication, len(e.foods)) for e in await store.list_diary(pid)],
            "periods": [(p.id, p.start, p.end) for p in await store.list_stress_periods(pid)],
            "medicines": [(m.id, m.start) for m in await store.list_medications(pid)],
            "appointments": [(a.id, a.date) for a in await store.list_appointments(pid)],
            "weights": await store.list_weights(pid),
            "confirmed": (await store.period_decisions(pid)).confirmed,
            "checks": sorted(c.created_at.astimezone(insights.tz) for c in await store.list_meal_checks(pid)),
        }

    async def go():
        insights = _Clock(any_store, knowledge)
        flow = MealCheckFlow(knowledge, Unavailable(), Unavailable(), Scrubber(), any_store)
        patient = await seed_persona(persona, any_store, knowledge, insights, flow)
        created = insights.today()

        # Nine days later. Meanwhile someone logged one day, edited the last sample day and weighed in.
        own = created + timedelta(days=2)
        await any_store.save_diary(patient.id, diary_entry(own, pain=3).model_copy(update={"notes": "mine"}))
        edited = [e for e in await any_store.list_diary(patient.id) if e.day < created][-1]
        await any_store.save_diary(patient.id, edited.model_copy(
            update={"notes": "edited", "completed_at": edited.completed_at + timedelta(minutes=3, microseconds=7)}))
        await any_store.save_weight(patient.id, own, 61.1)
        await any_store.add_stress_period(patient.id, StressPeriodOut(id="own", type="family", name="Trip", start=own, end=own))
        insights.at = insights.at + timedelta(days=9)
        today = insights.today()

        shape = _shape(persona, build_menu(knowledge), *_config(persona.history, build_menu(knowledge)))
        assert await move_sample(any_store, patient.id, shape, today, insights.tz)
        after = await snapshot(any_store, insights)
        entries = {e.day: e for e in await any_store.list_diary(patient.id)}
        assert entries[own].notes == "mine" and entries[edited.day].notes == "edited"
        assert (own, 61.1) in after["weights"] and ("own", own, own) in after["periods"]
        assert max(entries) == edited.day + timedelta(days=8) or max(entries) == today - timedelta(days=1)

        assert not await move_sample(any_store, patient.id, shape, today, insights.tz)  # a second run changes nothing
        assert await snapshot(any_store, insights) == after

        # Apart from the person's own records, the account is what a fresh one would be today.
        fresh_store = MemoryStore()
        fresh_insights = _Clock(fresh_store, knowledge)
        fresh_insights.at = insights.at
        await seed_persona(persona, fresh_store, knowledge, fresh_insights,
                           MealCheckFlow(knowledge, Unavailable(), Unavailable(), Scrubber(), fresh_store))
        fresh = await snapshot(fresh_store, fresh_insights)
        mine = {own, edited.day, edited.day + timedelta(days=9)}  # the edited day left a gap where it would have moved to
        assert [d for d in after["diary"] if d[0] not in mine] == [d for d in fresh["diary"] if d[0] not in mine]
        assert [p for p in after["periods"] if p[0] != "own"] == fresh["periods"]
        assert after["medicines"] == fresh["medicines"] and after["appointments"] == fresh["appointments"]
        assert [w for w in after["weights"] if w[0] != own] == [w for w in fresh["weights"] if w[0] != own]
        assert after["confirmed"] == fresh["confirmed"]
        assert after["checks"][-1] == fresh["checks"][-1]
        for back in (1, 2):
            day = today - timedelta(days=back)
            if day not in mine:
                assert await any_store.doses_taken(patient.id, day) == await fresh_store.doses_taken(patient.id, day)
    run(go())
