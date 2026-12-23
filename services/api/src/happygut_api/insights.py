"""Personal insights (spec 003): day records from the diary, the Flare Pattern Finder, remission /
flare periods, the flare-risk outlook and the pre-visit report.

All numbers come from deterministic engine code. This module only gathers the inputs and
shapes the outputs; the client turns the numbers into sentences from fixed templates.
"""

from __future__ import annotations

import asyncio
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from happygut_engine import (
    THRESHOLDS,
    Component,
    DayRecord,
    DiseaseState,
    Level,
    index_for,
    PatternResult,
    PersonalEvidence,
    detect_periods,
    exposure,
    find_patterns,
    flare_risk,
    index_name,
    kind_by_day,
    personal_evidence,
    worse_days,
)
from happygut_engine import dose_model
from happygut_engine import food_test as ft
from happygut_engine.explain import explain_day
from happygut_engine.flare_features import features as flare_features
from happygut_engine.simulate import MenuItem, SimConfig
from happygut_engine.story import story as story_steps
from happygut_engine.flare_risk import DEFAULT_RISK_CONFIG
from happygut_engine.patterns import LIKELY, PATTERNS_V02, POSSIBLE, dose_cutoffs
from happygut_engine.periods import DEFAULT_PERIOD_CONFIG, FLARE, REMISSION, Period
from happygut_engine.verdict import assess_dish
from happygut_engine.weight import DEFAULT_WEIGHT_CONFIG, WeightEntry, weight_trend
from happygut_engine.weight import SOURCE as WEIGHT_SOURCE

from . import flare_model
from .diary import PORTION_FACTOR, DiaryEntry, StressPeriodOut
from .knowledge import Knowledge
from .store import NotSupported, Patient, PeriodDecisions, Store

SCOPES = ("all", REMISSION, FLARE)
# The Pattern Finder the app runs. v0.2: food links from the day's total (level x portion over every dish)
# and from one strong dish; "bothered me" marks are not proof (evals/RESULTS.md section 1c).
PATTERN_CONFIG = PATTERNS_V02
MIN_DAYS_FOR_PATTERNS = 14
MIN_DAYS_FOR_MODEL = 14  # the model was trained from day 14 of each diary
RECENT_DAYS_SHOWN = 4  # the last times a factor happened, shown on its card with what followed
TOP_DISHES_SHOWN = 4
HUNCH_MIN_TICKS = 3  # a dish ticked "bothered me" at least this often is shown as one of the person's hunches
HUNCHES_SHOWN = 4
BEFORE_FLARE_DAYS = 7
DISHES_PER_REASON = 4
# Stricturing Crohn's: the test never asks for more of these (Constitution rule 4).
STRICTURE_COMPONENTS = frozenset({Component.INSOLUBLE_FIBRE, Component.SKINS_SEEDS_NUTS})
# Habits that come with a true habit in the simulator (and in life): reported apart in the story's reveal.
COMPANIONS = {"sleep:late_night": ("sleep:short", "sleep:poor_quality"), "period:exam": ("stress:high", "sleep:late_night",
              "sleep:short", "sleep:poor_quality", "medication:missed_dose")}


@dataclass(frozen=True)
class Simulation:
    """A simulated persona's hidden truth and simulator settings (demo accounts only), for the story's
    reveal and for simulating a food test."""

    config: SimConfig
    menu: list[MenuItem]
    truth: dict[str, str]  # factor -> how it works (a code the client words: one_dish, day_total, habit, period)
    beliefs: tuple[str, ...] = ()  # dish ids the person believes upset them, which don't


@dataclass
class Bundle:
    entries: list[DiaryEntry]
    records: list[DayRecord]
    periods: list[Period]
    decisions: PeriodDecisions
    stress_periods: list[StressPeriodOut]
    index: str
    patterns: dict[str, list[PatternResult]]
    cache: dict = field(default_factory=dict)  # story, the dose model, food-test results: rebuilt when the diary changes


class Insights:
    def __init__(self, store: Store, knowledge: Knowledge, timezone: str = "Asia/Dhaka"):
        self.store, self.knowledge = store, knowledge
        self.tz = ZoneInfo(timezone)
        self._cache: dict[str, tuple[int, Bundle]] = {}
        self.simulations: dict[str, Simulation] = {}

    def forget(self, patient_id: str) -> None:
        self._cache.pop(patient_id, None)

    # ------------------------------------------------------------ time

    def now(self) -> datetime:
        return datetime.now(self.tz)

    def today(self) -> date:
        return self.now().date()

    # ------------------------------------------------------------ inputs

    def _components(self, entry: DiaryEntry) -> tuple[dict[Component, Level], dict[Component, float], bool]:
        """The day's strongest level and total dose (level x portion, summed over dishes) per component."""
        comps: dict[Component, Level] = {}
        doses: dict[Component, float] = {}
        resolved = False
        for food in entry.foods:
            if not food.dish_id:
                continue
            try:
                evidence = self.knowledge.evidence(food.dish_id, 1.0, 1.0)
            except KeyError:
                continue
            resolved = True
            factor = PORTION_FACTOR[food.portion or "normal"]
            for comp, level in evidence.components.items():
                if level is not None:
                    comps[comp] = max(comps.get(comp, Level.NONE), level)
                    doses[comp] = doses.get(comp, 0.0) + int(level) * factor
        return comps, doses, resolved or not entry.foods

    async def bundle(self, patient: Patient) -> Bundle:
        version = await self.store.data_version(patient.id)
        cached = self._cache.get(patient.id)
        if cached and cached[0] == version:
            return cached[1]
        entries = await self.store.list_diary(patient.id)
        decisions = await self.store.period_decisions(patient.id)
        stress = await self.store.list_stress_periods(patient.id)
        name = index_name(patient.diagnosis)
        scores = {e.day: e.index.score for e in entries}
        periods = detect_periods(scores, name, sorted(decisions.rejected), decisions.manual)
        kinds = kind_by_day(periods)
        records = []
        for e in entries:
            comps, doses, has_food_log = self._components(e)
            records.append(DayRecord(
                day=e.day, index=e.index.score, food_reaction=any(f.reactions for f in e.foods), components=comps,
                doses=doses,
                has_food_log=has_food_log and bool(e.foods), late_night=e.late_night, sleep_hours=e.sleep_hours,
                sleep_quality=e.sleep.quality, stress=e.stress,
                period_types=frozenset(p.type for p in stress if p.start <= e.day <= p.end),
                medication=e.medication, period_kind=kinds.get(e.day),
            ))
        bundle = Bundle(entries, records, periods, decisions, stress, name, {})
        self._cache[patient.id] = (version, bundle)
        return bundle

    def _patterns(self, b: Bundle, scope: str) -> list[PatternResult]:
        if scope not in b.patterns:
            b.patterns[scope] = find_patterns(b.records, None if scope == "all" else scope, config=PATTERN_CONFIG)
        return b.patterns[scope]

    # ------------------------------------------------------------ used by the meal check

    async def personal_evidence(self, patient: Patient) -> dict[Component, PersonalEvidence]:
        b = await self.bundle(patient)
        if len(b.records) < MIN_DAYS_FOR_PATTERNS:
            return {}
        return personal_evidence(self._patterns(b, "all"), PATTERN_CONFIG)

    def _flare_status(self, p: Period, d: PeriodDecisions) -> str:
        return "confirmed" if p.source == "user" or p.start in d.confirmed else "pending"

    async def effective_state(self, patient: Patient) -> DiseaseState:
        """A confirmed, ongoing flare sets the verdict's disease state (spec 003 FR-023)."""
        b = await self.bundle(patient)
        if not b.periods:
            return patient.state
        last = b.periods[-1]
        if last.kind == FLARE and self._flare_status(last, b.decisions) == "confirmed":
            return DiseaseState.FLARE
        return DiseaseState.REMISSION

    # ------------------------------------------------------------ outputs

    async def days(self, patient: Patient, limit: int = 180) -> list[dict]:
        b = await self.bundle(patient)
        out = []
        worse = worse_days(b.records, PATTERN_CONFIG)
        for e, r in list(zip(b.entries, b.records))[-limit:]:
            out.append({
                "worse": e.day in worse,
                "date": e.day.isoformat(), "index": e.index.score, "stools": e.stool.count, "pain": e.pain,
                "wellbeing": e.wellbeing, "blood": e.stool.blood, "sleep_hours": e.sleep_hours, "late_night": e.late_night,
                "stress": e.stress, "medication": e.medication, "period_kind": r.period_kind,
                "tags": sorted(r.period_types), "food_reaction": r.food_reaction,
            })
        return out

    async def patterns(self, patient: Patient, scope: str) -> dict:
        b = await self.bundle(patient)
        scoped = [r for r in b.records if scope == "all" or r.period_kind == scope]
        enough = len(scoped) >= MIN_DAYS_FOR_PATTERNS
        results = []
        timeline: list[dict] = []
        hunches: list[dict] = []
        if enough:
            cutoffs = dose_cutoffs(b.records, PATTERN_CONFIG)
            worse = worse_days(b.records, PATTERN_CONFIG)
            timeline = [{"date": r.day.isoformat(), "index": r.index, "worse": r.day in worse} for r in scoped]
            for p in self._patterns(b, scope):
                cut = cutoffs if p.basis == "day_total" else None
                on = [r.index for r in scoped if r.index is not None and exposure(r, p.factor, PATTERN_CONFIG, cut)]
                off = [r.index for r in scoped if r.index is not None and exposure(r, p.factor, PATTERN_CONFIG, cut) is False]
                exposed_days = [r.day for r in scoped if exposure(r, p.factor, PATTERN_CONFIG, cut)]
                results.append({
                    "factor": p.factor, "group": p.group, "label": p.label, "exposures": p.exposures, "hits": p.hits,
                    "baseline_days": p.baseline_days, "baseline_hits": p.baseline_hits,
                    "exposed_rate": p.exposed_rate, "baseline_rate": p.baseline_rate, "probability": p.probability,
                    "ci_low": p.ci_low, "ci_high": p.ci_high, "window_days": list(p.window_days),
                    "overlaps_with": list(p.overlaps_with), "basis": p.basis or None,
                    "avg_index_exposed": round(statistics.mean(on), 1) if on else None,
                    "avg_index_unexposed": round(statistics.mean(off), 1) if off else None,
                    **self._day_details(b, p, exposed_days, worse),
                })
            hunches = self._hunches(b, scope, self._patterns(b, scope))
        return {
            "scope": scope, "days_logged": len(scoped), "min_days": MIN_DAYS_FOR_PATTERNS, "enough_data": enough,
            "index_name": b.index, "results": results, "version": PATTERN_CONFIG.version, "timeline": timeline,
            "hunches": hunches,
            "is_synthetic": patient.is_synthetic,
        }

    def _hunches(self, b: Bundle, scope: str, patterns: list[PatternResult]) -> list[dict]:
        """Dishes the person often ticked as bothering them, against what their diary shows: for each,
        which of its components (medium or high in the dish) are linked to worse days. People's own
        guesses are often wrong; this lets them compare."""
        kinds = {r.day: r.period_kind for r in b.records}
        label = {p.factor: p.label for p in patterns}
        ticks: dict[str, list] = {}
        for e in b.entries:
            if scope != "all" and kinds.get(e.day) != scope:
                continue
            for f in e.foods:
                if f.dish_id:
                    row = ticks.setdefault(f.dish_id, [f.name, f.name_bn, 0, 0])
                    row[3] += 1
                    row[2] += bool(f.reactions)
        out = []
        for dish_id, (name, name_bn, n_ticks, eaten) in sorted(ticks.items(), key=lambda kv: (-kv[1][2], kv[0])):
            if n_ticks < HUNCH_MIN_TICKS or len(out) >= HUNCHES_SHOWN:
                continue
            try:
                comps = self.knowledge.evidence(dish_id, 1.0, 1.0).components
            except KeyError:
                continue
            linked = sorted(f"food:{c.value}" for c, lvl in comps.items()
                            if lvl is not None and lvl >= Level.MEDIUM and label.get(f"food:{c.value}") in (LIKELY, POSSIBLE))
            out.append({"name": name, "name_bn": name_bn, "ticks": n_ticks, "eaten": eaten, "linked": linked})
        return out

    def _day_details(self, b: Bundle, p: PatternResult, exposed: list[date], worse: set[date]) -> dict:
        """Day-level evidence for a pattern card: the days it happened, the last few with what followed,
        and for foods the dishes it came from. Facts from the diary only; the client words them."""
        entries = {e.day: e for e in b.entries}
        logged = {r.day for r in b.records if r.index is not None}
        group, _, name = p.factor.partition(":")
        component = Component(name) if group == "food" else None

        def dishes(entry: DiaryEntry) -> list[tuple[str, str, str | None, str | None, int]]:
            out = []
            for f in entry.foods:
                if not f.dish_id or component is None:
                    continue
                try:
                    level = self.knowledge.evidence(f.dish_id, 1.0, 1.0).components.get(component)
                except KeyError:
                    continue
                needed = Level.LOW if p.basis == "day_total" else PATTERN_CONFIG.food_min_level
                if level is not None and level >= needed:
                    out.append((f.dish_id, f.name, f.name_bn, f.portion, int(level)))
            return out

        recent = []
        for d in sorted(exposed, reverse=True)[:RECENT_DAYS_SHOWN]:
            e = entries.get(d)
            window = [d + timedelta(days=o) for o in p.window_days]
            seen = [w for w in window if w in logged]
            worse_on = next((w for w in window if w in worse), None)
            item: dict = {"date": d.isoformat(), "outcome": "unknown" if not seen else "worse" if worse_on else "fine",
                          "worse_after_days": (worse_on - d).days if worse_on else None}
            if e is not None and component is not None:
                item["foods"] = [{"name": n, "name_bn": bn, "portion": por, "level": lvl}
                                 for _, n, bn, por, lvl in sorted(dishes(e), key=lambda x: -x[4])[:4]]
            elif e is not None and group == "sleep":
                item["sleep"] = {"bedtime": e.sleep.bedtime, "hours": e.sleep_hours, "quality": e.sleep.quality}
            elif e is not None and group == "stress":
                item["stress"] = e.stress
            elif group == "period":
                item["period"] = next((s.name for s in b.stress_periods if s.type == name and s.start <= d <= s.end), None)
            recent.append(item)

        top: list[dict] = []
        if component is not None:
            counts: dict[str, list] = {}
            for d in exposed:
                if d in entries:
                    for dish_id, n, bn, _, _ in {x[0]: x for x in dishes(entries[d])}.values():
                        counts.setdefault(dish_id, [n, bn, 0])[2] += 1
            top = [{"name": n, "name_bn": bn, "days": c}
                   for n, bn, c in sorted(counts.values(), key=lambda x: (-x[2], x[0]))[:TOP_DISHES_SHOWN]]
        return {"days": [d.isoformat() for d in exposed], "recent": recent, "top_dishes": top}

    def _summary(self, b: Bundle, kind: str) -> dict:
        pairs = [(e, r) for e, r in zip(b.entries, b.records) if r.period_kind == kind]
        if not pairs:
            return {"days": 0, "periods": 0}
        idx = [e.index.score for e, _ in pairs]
        sleep = [e.sleep_hours for e, _ in pairs if e.sleep_hours is not None]
        return {
            "days": len(pairs),
            "periods": sum(1 for p in b.periods if p.kind == kind),
            "avg_index": round(statistics.mean(idx), 1),
            "worst_index": max(idx),
            "avg_stools": round(statistics.mean(e.stool.count for e, _ in pairs), 1),
            "days_with_blood": sum(1 for e, _ in pairs if e.stool.blood != "none"),
            "avg_pain": round(statistics.mean(e.pain for e, _ in pairs), 1),
            "avg_sleep_hours": round(statistics.mean(sleep), 1) if sleep else None,
            "late_nights": sum(1 for _, r in pairs if r.late_night),
            "patterns_available": len(pairs) >= MIN_DAYS_FOR_PATTERNS,
        }

    def _before_flares(self, b: Bundle) -> list[dict]:
        watched = [p for p in self._patterns(b, "all") if p.label in (LIKELY, POSSIBLE)] if len(b.records) >= MIN_DAYS_FOR_PATTERNS else []
        cutoffs = dose_cutoffs(b.records, PATTERN_CONFIG)
        by_day = {r.day: r for r in b.records}
        out = []
        for p in b.periods:
            if p.kind != FLARE:
                continue
            window = [by_day[d] for d in (p.start - timedelta(days=i) for i in range(1, BEFORE_FLARE_DAYS + 1)) if d in by_day]
            factors = []
            for w in watched:
                cut = cutoffs if w.basis == "day_total" else None
                count = sum(1 for r in window if exposure(r, w.factor, PATTERN_CONFIG, cut))
                if count:
                    factors.append({"factor": w.factor, "count": count})
            factors.sort(key=lambda f: -f["count"])
            out.append({"flare_start": p.start.isoformat(), "days_logged": len(window), "factors": factors[:6]})
        return out

    async def periods(self, patient: Patient) -> dict:
        b = await self.bundle(patient)
        th = THRESHOLDS[b.index]
        periods = []
        for p in b.periods:
            status = self._flare_status(p, b.decisions) if p.kind == FLARE else "confirmed"
            periods.append({"kind": p.kind, "start": p.start.isoformat(), "end": p.end.isoformat(), "days": p.days,
                            "source": p.source, "ongoing": p.ongoing, "status": status})
        state = await self.effective_state(patient)
        return {
            "index_name": b.index,
            "thresholds": {"active_at": th.active_at, "remission_below": th.remission_below},
            "rules": {"window_days": DEFAULT_PERIOD_CONFIG.window_days, "active_days_needed": DEFAULT_PERIOD_CONFIG.active_days_needed,
                      "calm_days_to_end": DEFAULT_PERIOD_CONFIG.calm_days_to_end, "version": DEFAULT_PERIOD_CONFIG.version},
            "days_logged": len(b.entries), "min_days": DEFAULT_PERIOD_CONFIG.min_days_logged,
            "periods": periods, "pending": [p for p in periods if p["status"] == "pending"],
            "current_kind": b.periods[-1].kind if b.periods else None,
            "current_state": state.value,
            "summaries": {REMISSION: self._summary(b, REMISSION), FLARE: self._summary(b, FLARE)},
            "before_flares": self._before_flares(b),
            "is_synthetic": patient.is_synthetic,
        }

    async def flare_risk(self, patient: Patient) -> dict:
        b = await self.bundle(patient)
        today = self.today()
        horizon = DEFAULT_RISK_CONFIG.horizon_days
        upcoming = [p for p in b.stress_periods if today < p.start <= today + timedelta(days=horizon)]
        enough = len(b.records) >= MIN_DAYS_FOR_PATTERNS
        as_of = max(b.records[-1].day, today - timedelta(days=1)) if b.records else today
        patterns = self._patterns(b, "all") if enough else []
        # The app may only say "your symptoms get worse in periods like this" when the diary shows it.
        linked = {p.factor for p in patterns if p.label in (LIKELY, POSSIBLE)}
        out = flare_risk(b.records, patterns, [p.type for p in upcoming], as_of,
                         pattern_config=PATTERN_CONFIG)
        return {
            "model": self._flare_model(b, as_of, bool(upcoming)),
            "score": out.score, "level": out.level, "horizon_days": out.horizon_days, "as_of": out.as_of.isoformat(),
            "enough_data": enough, "version": out.version,
            "drivers": [{"code": d.code, "points": d.points, "factor": d.factor, "count": d.count, "value": d.value}
                        for d in out.drivers],
            "upcoming_periods": [{"id": p.id, "type": p.type, "name": p.name, "start": p.start.isoformat(),
                                  "end": p.end.isoformat(), "days_until": (p.start - today).days,
                                  "linked": f"period:{p.type}" in linked} for p in upcoming],
            "is_synthetic": patient.is_synthetic,
        }

    def _flare_model(self, b, as_of: date, period_soon: bool) -> dict | None:
        """The v1 estimate (flare_model.py), shown next to v0. None when the model isn't installed."""
        model = flare_model.load()
        if model is None:
            return None
        if b.records and b.records[-1].period_kind == FLARE:
            return {"version": model.card["version"], "in_flare": True}  # it predicts new flares only
        if len(b.records) < MIN_DAYS_FOR_MODEL:
            return {"version": model.card["version"], "in_flare": False, "enough_data": False}
        row = flare_features(b.records, as_of, active_at=THRESHOLDS[b.index].active_at, stressful_period_soon=period_soon,
                             flare_days={r.day for r in b.records if r.period_kind == FLARE})
        return {**model.predict(row), "in_flare": False, "enough_data": True, "index_scale": b.index,
                "scale_checked": b.index == "HBI"}

    async def weight(self, patient: Patient) -> dict:
        """Weigh-ins, the trend and any loss past the GLIM threshold (engine/weight.py)."""
        today = self.today()
        rows = await self.store.list_weights(patient.id)
        trend = weight_trend([WeightEntry(d, kg) for d, kg in rows], today)
        point = lambda e: {"date": e.day.isoformat(), "kg": e.kg}
        c = DEFAULT_WEIGHT_CONFIG
        return {
            "today": today.isoformat(),
            "entries": [{"date": d.isoformat(), "kg": kg} for d, kg in rows],
            "latest": point(trend.latest) if trend.latest else None,
            "changes": [{"days": ch.days, "since": ch.since.isoformat(), "from_kg": ch.from_kg, "kg": ch.kg, "percent": ch.percent}
                        for ch in trend.changes],
            "loss": None if trend.loss is None else {
                "level": trend.loss.level, "window": trend.loss.window, "peak": point(trend.loss.peak),
                "kg": trend.loss.kg, "percent": trend.loss.percent},
            "due": trend.due,
            "thresholds": {"recent_percent": c.recent_loss_percent, "long_percent": c.long_loss_percent,
                           "larger_percent": c.larger_loss_percent, "min_kg": c.min_kg, "max_kg": c.max_kg},
            "source": WEIGHT_SOURCE,
            "version": c.version,
            "is_synthetic": patient.is_synthetic,
        }

    async def report(self, patient: Patient, days: int = 90) -> dict:
        b = await self.bundle(patient)
        today = self.today()
        since = today - timedelta(days=days)
        recent = [e for e in b.entries if e.day >= since]
        with_med = [e for e in recent if e.medication != "na"]
        patterns = await self.patterns(patient, "all")
        periods = await self.periods(patient)
        checks = await self.store.list_meal_checks(patient.id, limit=200)
        verdicts: dict[str, int] = {}
        for c in checks:
            if c.created_at.astimezone(self.tz).date() >= since:
                verdicts[c.verdict] = verdicts.get(c.verdict, 0) + 1
        return {
            "generated_at": self.now().isoformat(), "from": since.isoformat(), "to": today.isoformat(),
            "patient": {"display_name": patient.display_name, "diagnosis": patient.diagnosis.value,
                        "phenotypes": sorted(patient.phenotypes), "current_state": periods["current_state"]},
            "index_name": b.index,
            "days_logged": len(recent), "days_in_range": days,
            "series": [{"date": e.day.isoformat(), "index": e.index.score} for e in recent],
            "avg_index": round(statistics.mean(e.index.score for e in recent), 1) if recent else None,
            "worst_index": max((e.index.score for e in recent), default=None),
            "days_with_blood": sum(1 for e in recent if e.stool.blood != "none"),
            "adherence": {"taken": sum(1 for e in with_med if e.medication == "taken"),
                          "missed": sum(1 for e in with_med if e.medication == "missed"), "logged": len(with_med)},
            "periods": [p for p in periods["periods"] if p["end"] >= since.isoformat()],
            "contributors": [r for r in patterns["results"] if r["label"] in (LIKELY, POSSIBLE)],
            "risk": await self.flare_risk(patient),
            "meal_verdicts": verdicts,
            "weight": await self._report_weight(patient, since),
            **await self._report_care(patient, today),
            "is_synthetic": patient.is_synthetic,
        }

    async def _report_care(self, patient: Patient, today: date) -> dict:
        """The patient's own medicine list and next tests, as they entered them (no advice)."""
        try:
            meds = await self.store.list_medications(patient.id)
            upcoming = [a for a in await self.store.list_appointments(patient.id) if a.date >= today][:4]
        except NotSupported:
            return {"medications": [], "appointments": []}
        return {"medications": [{"name": m.name, "times": m.times, "every_days": m.every_days, "note": m.note} for m in meds],
                "appointments": [a.model_dump(mode="json") for a in upcoming]}

    async def _report_weight(self, patient: Patient, since: date) -> dict | None:
        try:
            w = await self.weight(patient)
        except NotSupported:
            return None
        if w["latest"] is None:
            return None
        in_range = [e for e in w["entries"] if e["date"] >= since.isoformat()]
        return {"latest": w["latest"], "first_in_range": in_range[0] if in_range else None, "weigh_ins": len(in_range),
                "changes": w["changes"], "loss": w["loss"]}

    # ------------------------------------------------------------ story mode (roadmap F5)

    async def story(self, patient: Patient) -> dict:
        """What the Pattern Finder knew after week 2, 4, 6 ... of the diary, rerun on the diary up to each
        step; for a simulated persona, the hidden truth to reveal at the end."""
        b = await self.bundle(patient)
        if "story" not in b.cache:
            final = self._patterns(b, "all") if len(b.records) >= MIN_DAYS_FOR_PATTERNS else None
            b.cache["story"] = await asyncio.to_thread(story_steps, b.records, PATTERN_CONFIG, final=final)
        steps = b.cache["story"]
        worse = worse_days(b.records, PATTERN_CONFIG)
        out_steps = []
        for st in steps:
            counts = {label: sum(1 for r in st.results if r.label == label) for label in (LIKELY, POSSIBLE, "not_linked", "not_enough_data")}
            out_steps.append({
                "week": st.week, "until": st.until.isoformat(), "days_logged": st.days_logged, "enough_data": st.enough_data,
                "is_now": st.is_now, "counts": counts,
                "found": [{"factor": r.factor, "label": r.label, "probability": r.probability, "basis": r.basis or None,
                           "exposures": r.exposures} for r in st.results if r.label in (LIKELY, POSSIBLE)],
            })
        return {
            "index_name": b.index, "min_days": MIN_DAYS_FOR_PATTERNS, "version": PATTERN_CONFIG.version,
            "timeline": [{"date": r.day.isoformat(), "index": r.index, "worse": r.day in worse} for r in b.records],
            "steps": out_steps, "truth": self._truth(patient, b, steps), "is_synthetic": patient.is_synthetic,
        }

    def _truth(self, patient: Patient, b: Bundle, steps) -> dict | None:
        sim = self.simulations.get(patient.id)
        if sim is None or not patient.is_synthetic or not steps:
            return None
        final = {r.factor: r for r in steps[-1].results}

        def first_likely(factor: str) -> int | None:
            return next((st.week for st in steps if any(r.factor == factor and r.label == LIKELY for r in st.results)), None)

        factors = [{"factor": f, "how": how, "label": final[f].label if f in final else None,
                    "first_likely_week": first_likely(f)} for f, how in sim.truth.items()]
        flagged = [r for r in steps[-1].results if r.label in (LIKELY, POSSIBLE) and r.factor not in sim.truth]
        companions = {c for f in sim.truth for c in COMPANIONS.get(f, ())}
        also = [{"factor": r.factor, "label": r.label,
                 "companion": r.factor in companions or any(o in sim.truth for o in r.overlaps_with)} for r in flagged]
        beliefs = []
        for dish_id in sim.beliefs:
            eaten = [f for e in b.entries for f in e.foods if f.dish_id == dish_id]
            if not eaten:
                continue
            try:
                comps = self.knowledge.evidence(dish_id, 1.0, 1.0).components
            except KeyError:
                continue
            linked = sorted(f"food:{c.value}" for c, lvl in comps.items() if lvl is not None and lvl >= Level.MEDIUM
                            and f"food:{c.value}" in final and final[f"food:{c.value}"].label in (LIKELY, POSSIBLE))
            beliefs.append({"name": eaten[0].name, "name_bn": eaten[0].name_bn, "eaten": len(eaten),
                            "ticks": sum(1 for f in eaten if f.reactions), "linked": linked})
        return {"factors": factors, "also_flagged": also, "beliefs": beliefs}

    # ------------------------------------------------------------ why was this day worse? (roadmap F6)

    def _model(self, b: Bundle) -> dose_model.Fitted | None:
        if "model" not in b.cache:
            b.cache["model"] = dose_model.fit_model(b.records, PATTERN_CONFIG.ridge)
        return b.cache["model"]

    async def explain(self, patient: Patient, day: date) -> dict:
        b = await self.bundle(patient)
        enough = len(b.records) >= MIN_DAYS_FOR_PATTERNS
        patterns = {p.factor: p for p in (self._patterns(b, "all") if enough else [])}
        linked = {f for f, p in patterns.items() if p.label in (LIKELY, POSSIBLE)}
        one_dish = {}
        for f in linked:
            p = patterns[f]
            if p.group == "food" and p.basis != "day_total":
                on = [r.index for r in b.records if r.index is not None and exposure(r, f, PATTERN_CONFIG)]
                off = [r.index for r in b.records if r.index is not None and exposure(r, f, PATTERN_CONFIG) is False]
                if on and off:
                    one_dish[f] = round(statistics.mean(on) - statistics.mean(off), 2)
        ex = explain_day(b.records, day, linked, PATTERN_CONFIG.ridge, self._model(b) if enough else None, one_dish)
        entries = {e.day: e for e in b.entries}
        reasons = []
        for r in ex.reasons:
            item = {"factor": r.factor, "label": patterns[r.factor].label, "points": r.points, "share": r.share,
                    "on_day": r.on_day, "day_before": r.day_before, "dose": r.dose, "dose_day_before": r.dose_day_before,
                    "high_dose": r.high_dose}
            item.update(self._reason_details(b, entries, r, day))
            reasons.append(item)
        return {
            "date": day.isoformat(), "index_name": b.index, "index": ex.index, "usual": ex.usual, "rise": ex.rise,
            "worse": ex.worse, "enough_data": ex.enough_data, "food_logged": ex.food_logged, "reasons": reasons,
            "period_kind": next((r.period_kind for r in b.records if r.day == day), None),
            "unexplained_share": ex.unexplained_share, "version": PATTERN_CONFIG.version, "is_synthetic": patient.is_synthetic,
        }

    def _reason_details(self, b: Bundle, entries: dict, r, day: date) -> dict:
        """The diary facts behind a reason: which dishes, what time she went to bed, which period."""
        group, _, name = r.factor.partition(":")
        before = day - timedelta(days=1)
        if group == "food":
            comp = Component(name)
            dishes = []
            for when, d in (("day", day), ("day_before", before)):
                e = entries.get(d)
                for f in (e.foods if e else []):
                    if not f.dish_id:
                        continue
                    try:
                        level = self.knowledge.evidence(f.dish_id, 1.0, 1.0).components.get(comp)
                    except KeyError:
                        continue
                    if level is not None and level >= Level.MEDIUM:
                        dishes.append({"name": f.name, "name_bn": f.name_bn, "portion": f.portion, "level": int(level),
                                       "when": when})
            dishes.sort(key=lambda x: (x["when"] != "day", -x["level"]))
            return {"dishes": dishes[:DISHES_PER_REASON]}
        if r.factor == "sleep:late_night":
            nights = []
            for when, d in (("day", day), ("day_before", before)):
                e = entries.get(d)
                if e is not None and e.late_night:
                    nights.append({"when": when, "bedtime": e.sleep.bedtime})
            return {"nights": nights}
        if r.factor == "stress:high":
            return {"stress": [{"when": w, "level": entries[d].stress} for w, d in (("day", day), ("day_before", before))
                               if d in entries and (entries[d].stress or 0) >= PATTERN_CONFIG.high_stress_at]}
        if group == "period":
            return {"period": next((p.name for p in b.stress_periods if p.type == name and p.start <= day <= p.end), None)}
        return {}

    # ------------------------------------------------------------ 3-day food test (roadmap F7)

    async def food_test(self, patient: Patient, factor: str | None) -> dict:
        """A test plan for a linked food from the person's own dishes, whether it can be offered, and for a
        simulated persona the result of simulated test days (labelled simulated)."""
        b = await self.bundle(patient)
        enough = len(b.records) >= MIN_DAYS_FOR_PATTERNS
        patterns = self._patterns(b, "all") if enough else []
        foods = [p for p in patterns if p.group == "food" and p.label in (LIKELY, POSSIBLE)]
        chosen = next((p for p in foods if p.factor == factor), None) if factor else (foods[0] if foods else None)
        base = {"index_name": b.index, "candidates": [{"factor": p.factor, "label": p.label, "basis": p.basis or None}
                                                      for p in foods],
                "factor": chosen.factor if chosen else factor, "label": chosen.label if chosen else None,
                "plan": None, "simulated": None, "is_synthetic": patient.is_synthetic,
                "rules": {"more_days": ft.MORE_DAYS, "without_days": ft.WITHOUT_DAYS,
                          "unscored": list(ft.UNSCORED), "min_effect": ft.MIN_EFFECT,
                          "lead_in_days": ft.LEAD_IN_DAYS}}
        if not enough:
            return {**base, "available": False, "reason": "not_enough_data"}
        if chosen is None:
            return {**base, "available": False, "reason": "not_linked" if factor else "nothing_linked"}
        comp = Component(chosen.factor.split(":", 1)[1])
        if await self.effective_state(patient) == DiseaseState.FLARE:
            return {**base, "available": False, "reason": "in_flare"}
        if "stricturing" in patient.phenotypes and comp in STRICTURE_COMPONENTS:
            return {**base, "available": False, "reason": "stricture"}
        dishes = self._own_dishes(b, patient)
        hold = [Component(p.factor.split(":", 1)[1]) for p in foods]
        plan = ft.make_plan(b.records, dishes, comp, chosen.basis or "one_dish", hold)
        if plan is None:
            return {**base, "available": False, "reason": "no_plan"}
        names = {e_f.dish_id: (e_f.name, e_f.name_bn) for e in b.entries for e_f in e.foods if e_f.dish_id}
        days = [{"number": d.number, "phase": d.phase, "scored": d.scored, "dose": d.dose,
                 "foods": [{"dish_id": dish_id, "name": names[dish_id][0], "name_bn": names[dish_id][1], "meal": meal,
                            "level": int(next(x for x in dishes if x.dish_id == dish_id).components.get(comp) or 0)}
                           for dish_id, meal in d.foods]} for d in plan.days]
        out = {**base, "available": True, "reason": None,
               "plan": {"basis": plan.basis, "target_high": plan.target_high, "target_low": plan.target_low, "days": days,
                        "held_low": sorted(f"food:{c.value}" for c in hold if c != comp)}}
        sim = self.simulations.get(patient.id)
        if sim is not None and patient.is_synthetic:
            key = ("food_test", chosen.factor)
            if key not in b.cache:
                test = await asyncio.to_thread(ft.simulate_test, sim.config, sim.menu, plan)
                indices = {n + 1: index_for(patient.diagnosis, d.items).score for n, d in enumerate(test)}
                res = ft.score(plan, indices, ft.noise_sd(b.records))
                b.cache[key] = {"days": [{"number": n, "index": v} for n, v in indices.items()], "outcome": res.outcome,
                                "more_average": res.more_average, "without_average": res.without_average,
                                "difference": res.difference, "probability": res.probability, "noise_sd": res.noise_sd}
            out["simulated"] = b.cache[key]
        return out

    def _own_dishes(self, b: Bundle, patient: Patient) -> list[ft.Dish]:
        """The dishes this person logs, without any that a hard rule forbids them (strictures: insoluble fibre, skins,
        seeds, nuts). The test must never plan a dish the meal check would mark "Likely trigger" by rule."""
        rules = tuple(self.knowledge.rules())
        seen: dict[str, list] = {}
        for e in b.entries:
            for f in e.foods:
                if f.dish_id:
                    row = seen.setdefault(f.dish_id, [set(), 0])
                    row[0].add(f.time_of_day)
                    row[1] += 1
        out = []
        for dish_id, (meals, n) in seen.items():
            try:
                dish = self.knowledge.evidence(dish_id, 1.0, 1.0)
            except KeyError:
                continue
            if assess_dish(dish, patient.profile, rules, {}).hard_rule_ids:
                continue
            comps = dish.components
            out.append(ft.Dish(dish_id, frozenset(meals), {c: lvl for c, lvl in comps.items() if lvl is not None}, n))
        return out
