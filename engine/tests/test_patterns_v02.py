"""patterns-v0.2: day totals, the dose model, marks ignored, habits not blamed on food."""

from __future__ import annotations

import random
from datetime import date, timedelta

from happygut_engine import Component, Level
from happygut_engine import dose_model
from happygut_engine.patterns import (
    DEFAULT_PATTERN_CONFIG, LIKELY, PATTERNS_V02, DayRecord, find_patterns,
)

FRUCTANS, LACTOSE, FAT = Component.FRUCTANS, Component.LACTOSE, Component.FAT
START = date(2026, 1, 1)


def diary(days: int, seed: int, symptoms, *, late_rate: float = 0.0, marks: float = 0.0,
          food_on_late: float | None = None) -> list[DayRecord]:
    """``symptoms(doses, late)`` -> extra index points. Medium dishes only: fructans 2 per dish."""
    rng = random.Random(seed)
    out = []
    for d in range(days):
        late = rng.random() < late_rate
        dishes = rng.choice((1, 1, 2, 2, 2, 3, 3, 4))
        if food_on_late is not None:
            dishes = 4 if (late and rng.random() < food_on_late) or (not late and rng.random() < 0.15) else 1
        portions = [rng.choice((0.6, 1.0, 1.5)) for _ in range(dishes)]
        doses = {FRUCTANS: 2 * sum(portions), FAT: 2 * sum(portions[:1])}
        if rng.random() < 0.3:
            doses[LACTOSE] = 3.0
        index = max(0, round(3 + rng.gauss(0, 0.8) + symptoms(doses, late)))
        out.append(DayRecord(
            START + timedelta(days=d), index=index, food_reaction=rng.random() < marks,
            components={FRUCTANS: Level.MEDIUM, FAT: Level.MEDIUM,
                        **({LACTOSE: Level.HIGH} if LACTOSE in doses else {})},
            doses=doses, late_night=late, stress=1, medication="taken",
        ))
    return out


def food(results, component: Component):
    return next(r for r in results if r.factor == f"food:{component.value}")


def test_medium_dishes_adding_up_are_found_from_the_day_total():
    # No dish is ever high in fructans: only the day's total matters. v0.1 can't see it at all.
    days = diary(120, 1, lambda doses, late: 3.0 if doses[FRUCTANS] >= 6 else 0.0)
    v1 = find_patterns(days)
    assert all(r.factor != "food:fructans" or r.label != LIKELY for r in v1)
    v2 = food(find_patterns(days, config=PATTERNS_V02), FRUCTANS)
    assert v2.label == LIKELY and v2.basis == "day_total"
    assert v2.exposed_rate > v2.baseline_rate


def test_one_strong_dish_is_still_found():
    days = diary(120, 2, lambda doses, late: 3.0 if LACTOSE in doses else 0.0)
    r = food(find_patterns(days, config=PATTERNS_V02), LACTOSE)
    assert r.label == LIKELY


def test_bothered_me_marks_alone_are_not_proof():
    # Marks on 40% of days, symptoms unrelated to food: v0.1 counts every marked day as a worse day.
    days = diary(120, 3, lambda doses, late: 0.0, marks=0.4)
    assert not [r for r in find_patterns(days, config=PATTERNS_V02) if r.group == "food" and r.label == LIKELY]


def test_late_nights_are_not_blamed_on_the_food_eaten_with_them():
    # Big onion-and-garlic days come mostly with late nights; only the late night raises symptoms.
    days = diary(120, 4, lambda doses, late: 3.0 if late else 0.0, late_rate=0.3, food_on_late=0.8)
    results = find_patterns(days, config=PATTERNS_V02)
    assert food(results, FRUCTANS).label != LIKELY
    assert next(r for r in results if r.factor == "sleep:late_night").label == LIKELY


def test_dose_model_needs_enough_days():
    assert dose_model.fit(diary(12, 5, lambda doses, late: 0.0)) == {}
    fitted = dose_model.fit(diary(90, 5, lambda doses, late: 2.5 if doses[FRUCTANS] >= 6 else 0.0))
    assert fitted[FRUCTANS].effect > 1.0 and fitted[FRUCTANS].probability_above(0.5) > 0.95


def test_v01_is_unchanged_by_default():
    days = diary(60, 6, lambda doses, late: 0.0, marks=0.2)
    assert DEFAULT_PATTERN_CONFIG.version == "patterns-v0.1"
    assert all(r.basis == "" for r in find_patterns(days))
