"""Roadmap F5-F7: story mode, "why was this day worse?" and the 3-day food test."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from happygut_engine import Component, Level, hbi
from happygut_engine import food_test as ft
from happygut_engine.explain import MAX_REASONS, explain_day
from happygut_engine.patterns import LIKELY, POSSIBLE, PATTERNS_V02, DayRecord, find_patterns
from happygut_engine.simulate import Effect, MenuItem, SimConfig, simulate
from happygut_engine.story import story

FRUCTANS, FAT, LACTOSE, GOS = Component.FRUCTANS, Component.FAT, Component.LACTOSE, Component.GOS
START = date(2026, 1, 1)


def diary(days: int, seed: int = 3, rise: float = 3.0) -> list[DayRecord]:
    """Medium onion-and-garlic dishes adding up: a high day's total (6+) raises the index by ``rise``;
    late nights add 1.5 the same day."""
    rng = random.Random(seed)
    out = []
    for d in range(days):
        portions = [rng.choice((0.6, 1.0, 1.5)) for _ in range(rng.choice((1, 2, 2, 3, 4)))]
        doses = {FRUCTANS: 2 * sum(portions), FAT: rng.choice((1.0, 2.0, 2.0, 3.0))}
        late = rng.random() < 0.15
        index = max(0, round(2 + rng.gauss(0, 0.7) + (rise if doses[FRUCTANS] >= 6 else 0) + (1.5 if late else 0)))
        out.append(DayRecord(START + timedelta(days=d), index=index,
                             components={FRUCTANS: Level.MEDIUM, FAT: Level.MEDIUM}, doses=doses, late_night=late,
                             stress=1, medication="taken"))
    return out


# ---------------------------------------------------------------- story mode

def test_story_replays_the_pattern_finder_week_by_week():
    days = diary(100)
    steps = story(days, PATTERNS_V02)
    assert [s.week for s in steps] == [2, 4, 6, 8, 10, 12, 14, 15]
    assert steps[-1].is_now and not any(s.is_now for s in steps[:-1])
    assert steps[-1].until == days[-1].day and steps[-1].days_logged == 100
    assert [s.days_logged for s in steps] == sorted(s.days_logged for s in steps)
    assert steps[0].enough_data  # 14 days: just enough
    found = {r.factor: r.label for r in steps[-1].results}
    assert found["food:fructans"] == LIKELY


def test_story_needs_two_weeks_and_reuses_the_apps_final_result():
    days = diary(40)
    assert not story(days[:10], PATTERNS_V02)[0].enough_data
    final = find_patterns(days, config=PATTERNS_V02)
    steps = story(days, PATTERNS_V02, final=final)
    assert list(steps[-1].results) == final
    assert story([]) == []


# ---------------------------------------------------------------- why was this day worse?

def worst(days: list[DayRecord]) -> DayRecord:
    return max((r for r in days[30:] if r.doses[FRUCTANS] >= 7 and not r.late_night), key=lambda r: r.index)


def test_a_bad_day_is_put_down_to_its_big_onion_and_garlic_total():
    days = diary(100)
    day = worst(days)
    ex = explain_day(days, day.day, {"food:fructans", "sleep:late_night"})
    assert ex.worse and ex.enough_data and ex.rise >= 2
    top = ex.reasons[0]
    assert top.factor == "food:fructans" and top.points > 0.5 and top.on_day
    assert top.dose == pytest.approx(day.doses[FRUCTANS]) and top.high_dose is not None
    assert 0 < sum(r.share for r in ex.reasons) + ex.unexplained_share <= 1.0001
    assert len(ex.reasons) <= MAX_REASONS


def test_only_linked_factors_are_offered_as_reasons():
    days = diary(100)
    ex = explain_day(days, worst(days).day, linked=set())
    assert ex.reasons == () and ex.unexplained_share == 1.0


def test_a_calm_day_and_a_day_without_a_score():
    days = diary(100)
    calm = next(r for r in days[30:] if r.doses[FRUCTANS] < 3 and not r.late_night and r.index <= 2)
    assert not explain_day(days, calm.day, {"food:fructans"}).worse
    gap = [r if r.day != days[50].day else DayRecord(r.day, index=None) for r in days]
    ex = explain_day(gap, days[50].day, {"food:fructans"})
    assert not ex.enough_data and ex.reasons == ()
    assert not explain_day(days[:10], days[9].day, {"food:fructans"}).enough_data  # too little diary for the model


def test_one_rich_dish_shows_as_a_reason_from_its_typical_rise():
    days = diary(100)
    day = worst(days)
    days = [DayRecord(**{**r.__dict__, "components": {**r.components, LACTOSE: Level.HIGH}}) if r.day == day.day else r
            for r in days]
    ex = explain_day(days, day.day, {"food:fructans", "food:lactose"}, one_dish={"food:lactose": 2.0})
    milk = next(r for r in ex.reasons if r.factor == "food:lactose")
    assert milk.points == 2.0 and milk.on_day
    after = explain_day(days, day.day + timedelta(days=1), {"food:lactose"}, one_dish={"food:lactose": 2.0})
    assert all(r.points == 1.0 and r.day_before for r in after.reasons if r.factor == "food:lactose")


# ---------------------------------------------------------------- 3-day food test

RICE = MenuItem("rice", {}, frozenset({"noon", "evening"}), 3.0)
ROTI = MenuItem("roti", {}, frozenset({"morning"}), 1.5)
TEA = MenuItem("tea", {LACTOSE: Level.MEDIUM}, frozenset({"morning"}), 1.0)
DAL = MenuItem("dal", {FRUCTANS: Level.MEDIUM, GOS: Level.HIGH}, frozenset({"noon", "evening"}), 2.0)
CURRY = MenuItem("curry", {FRUCTANS: Level.MEDIUM, FAT: Level.MEDIUM}, frozenset({"noon", "evening"}), 1.5)
SABJI = MenuItem("sabji", {FRUCTANS: Level.MEDIUM}, frozenset({"noon", "evening"}), 1.5)
FISH = MenuItem("fish", {FAT: Level.LOW}, frozenset({"noon", "evening"}), 1.5)
LAU = MenuItem("lau", {FRUCTANS: Level.LOW}, frozenset({"noon", "evening"}), 1.5)
KACCHI = MenuItem("kacchi", {FAT: Level.HIGH, FRUCTANS: Level.MEDIUM}, frozenset({"noon", "evening"}), 0.5, rich=True)
MENU = [RICE, ROTI, TEA, DAL, CURRY, SABJI, FISH, LAU, KACCHI]


def dishes(times: dict[str, int] | None = None) -> list[ft.Dish]:
    times = times or {}
    return [ft.Dish(m.name, m.meals, m.components, times.get(m.name, 10)) for m in MENU]


def records_of(sim, config: SimConfig) -> list[DayRecord]:
    by = {m.name: m for m in MENU}
    out = []
    for s in sim:
        if not s.logged:
            continue
        doses: dict[Component, float] = {}
        comps: dict[Component, Level] = {}
        for f in s.foods:
            for c, lvl in by[f.name].components.items():
                doses[c] = doses.get(c, 0.0) + int(lvl) * f.portion
                comps[c] = max(comps.get(c, Level.NONE), lvl)
        out.append(DayRecord(START + timedelta(days=s.offset), index=hbi(s.items).score, components=comps, doses=doses,
                             late_night=s.late_night, stress=s.stress, medication=s.medication))
    return out


def test_plan_has_three_days_more_then_three_without():
    days = diary(100)
    plan = ft.make_plan(days, dishes(), FRUCTANS)
    assert plan is not None and plan.basis == "day_total"
    low, high = ft.targets(days, FRUCTANS)
    assert (plan.target_low, plan.target_high) == (low, high) and low < high
    assert [d.phase for d in plan.days] == ["more"] * 3 + ["without"] * 3
    assert [d.scored for d in plan.days] == [True, True, True, False, True, True]
    assert all(d.dose >= high for d in plan.days if d.phase == "more")
    assert all(d.dose <= max(low, 1) for d in plan.days if d.phase == "without")
    assert len({d.foods for d in plan.days if d.phase == "more"}) > 1  # the days differ


def test_plan_keeps_other_suspects_low_and_uses_one_rich_dish_when_that_is_the_link():
    days = diary(100)
    plan = ft.make_plan(days, dishes(), FRUCTANS, hold_low=[GOS, FAT])
    used = {f for d in plan.days for f, _ in d.foods}
    assert "dal" not in used and "curry" not in used and "kacchi" not in used and "sabji" in used
    rich = ft.make_plan(days, dishes(), FAT, basis="one_dish")
    assert rich.basis == "one_dish"
    assert all(sum(1 for f, _ in d.foods if f == "kacchi") == 1 for d in rich.days if d.phase == "more")
    assert not any(f == "kacchi" for d in rich.days if d.phase == "without" for f, _ in d.foods)


def test_no_plan_without_a_dish_that_carries_it():
    assert ft.make_plan(diary(100), dishes(), Component.CAFFEINE) is None


def test_scoring():
    plan = ft.make_plan(diary(100), dishes(), FRUCTANS)
    assert ft.score(plan, {1: 6, 2: 5, 3: 6, 4: 4, 5: 2, 6: 2}, 0.8).outcome == ft.LINKED
    assert ft.score(plan, {1: 2, 2: 2, 3: 3, 4: 2, 5: 2, 6: 3}, 0.8).outcome == ft.NOT_LINKED
    assert ft.score(plan, {1: 4, 2: 3, 3: 4, 4: 3, 5: 2, 6: 3}, 1.5).outcome == ft.UNCLEAR
    assert ft.score(plan, {1: 6, 5: 2}, 0.8).outcome == ft.INCOMPLETE
    noisy = ft.score(plan, {1: 6, 2: 5, 3: 6, 4: 4, 5: 2, 6: 2}, 4.0)
    assert noisy.outcome == ft.UNCLEAR  # the same difference means less for someone whose score jumps around


def test_noise_has_a_floor_and_a_cautious_default():
    assert ft.noise_sd(diary(100)) >= ft.MIN_NOISE_SD
    assert ft.noise_sd(diary(4)) == 1.5


@pytest.mark.parametrize("trigger, expected", [(True, ft.LINKED), (False, ft.NOT_LINKED)])
def test_simulated_test_confirms_a_real_trigger_and_clears_a_false_one(trigger, expected):
    effects = {FRUCTANS: Effect(2.5, 0.9, dose=6.0)} if trigger else {}
    config = SimConfig(days=90, seed=5, food_effects=effects)
    days = records_of(simulate(config, MENU), config)
    plan = ft.make_plan(days, dishes(), FRUCTANS)
    test = ft.simulate_test(config, MENU, plan)
    assert len(test) == 6 and [tuple((f.name, f.time_of_day) for f in t.foods) for t in test] == [d.foods for d in plan.days]
    assert all(f.portion == 1.0 for t in test for f in t.foods)
    result = ft.score(plan, {n + 1: hbi(t.items).score for n, t in enumerate(test)}, ft.noise_sd(days))
    assert result.outcome == expected
