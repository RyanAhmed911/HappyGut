"""Simulator realism settings: portions, dose effects, forgotten foods, wrong blame, beliefs, selective logging."""

from __future__ import annotations

from dataclasses import replace

from happygut_engine import Component, Level
from happygut_engine.simulate import Effect, MenuItem, SimConfig, day_dose, is_bland, simulate

MENU = [
    MenuItem("rice", {}),
    MenuItem("dal", {Component.FRUCTANS: Level.MEDIUM, Component.GOS: Level.MEDIUM}),
    MenuItem("chicken curry", {Component.FRUCTANS: Level.MEDIUM, Component.FAT: Level.MEDIUM,
                               Component.CAPSAICIN_SPICE: Level.MEDIUM}),
    MenuItem("bhorta", {Component.FRUCTANS: Level.MEDIUM, Component.CAPSAICIN_SPICE: Level.HIGH}, weight=0.4),
    MenuItem("doi", {Component.LACTOSE: Level.HIGH}, weight=0.5),
    MenuItem("biryani", {Component.FAT: Level.HIGH, Component.FRUCTANS: Level.MEDIUM}, rich=True),
]
BY_NAME = {m.name: m for m in MENU}
BASE = SimConfig(days=150, seed=5, flare_windows=((60, 72),))


def test_realism_off_logs_everything_eaten_at_normal_portions():
    for d in simulate(BASE, MENU):
        assert d.foods == d.eaten
        assert all(f.portion == 1.0 for f in d.eaten)


def test_realism_on_is_reproducible():
    cfg = replace(BASE, portions=True, forget_food_rate=0.2, false_blame_rate=0.5, calm_day_skip_rate=0.2,
                  bland_after_bad_rate=0.5, belief_foods=frozenset({"dal"}), belief_mark_rate=0.5)
    assert simulate(cfg, MENU) == simulate(cfg, MENU)


def test_portions_vary():
    portions = {f.portion for d in simulate(replace(BASE, portions=True), MENU) for f in d.eaten}
    assert portions == {0.6, 1.0, 1.5}


def test_dose_effect_fires_only_above_threshold_and_medium_dishes_add_up():
    # No dish is high in fructans, yet two or three medium dishes reach the threshold.
    cfg = replace(BASE, portions=True, food_effects={Component.FRUCTANS: Effect(2.0, 1.0, dose=4.0)})
    sim = simulate(cfg, MENU)
    fired_days = 0
    for d in sim:
        dose = day_dose([(BY_NAME[f.name], f.portion) for f in d.eaten], Component.FRUCTANS)
        assert ("food:fructans" in d.fired) == (dose >= 4.0)  # probability 1.0
        fired_days += "food:fructans" in d.fired
    assert 0 < fired_days < len(sim)


def test_forgotten_foods_are_eaten_but_not_logged():
    sim = simulate(replace(BASE, forget_food_rate=0.3), MENU)
    eaten = sum(len(d.eaten) for d in sim)
    logged = sum(len(d.foods) for d in sim)
    assert 0.6 * eaten < logged < 0.8 * eaten
    for d in sim:
        assert {f.name for f in d.foods} <= {f.name for f in d.eaten}


def test_wrong_blame_marks_a_food_on_bad_days_without_a_food_cause():
    sim = simulate(replace(BASE, false_blame_rate=1.0), MENU)  # no food effects at all
    marked = [d for d in sim if any(f.reactions for f in d.foods)]
    assert marked, "the flare's bad days should get wrongly blamed foods"
    assert all(d.load >= BASE.bad_day_load and not d.fired for d in marked)


def test_believed_bad_dish_is_marked_without_any_effect():
    sim = simulate(replace(BASE, belief_foods=frozenset({"dal"}), belief_mark_rate=1.0), MENU)
    marks = {f.name for d in sim for f in d.foods if f.reactions}
    assert marks == {"dal"}


def test_calm_days_are_skipped_more_often():
    off = simulate(BASE, MENU)
    on = simulate(replace(BASE, calm_day_skip_rate=0.5), MENU)
    calm = lambda sim: sum(d.logged for d in sim if d.load < BASE.bad_day_load)  # noqa: E731
    bad = lambda sim: sum(d.logged for d in sim if d.load >= BASE.bad_day_load)  # noqa: E731
    assert calm(on) < 0.7 * calm(off)
    assert bad(on) == bad(off)


def test_bland_food_after_bad_days():
    def bland_share(rate: float) -> float:
        sim = simulate(replace(BASE, bland_after_bad_rate=rate), MENU)
        after_bad = [d for prev, d in zip(sim, sim[1:]) if prev.load >= BASE.bad_day_load]
        foods = [BY_NAME[f.name] for d in after_bad for f in d.eaten]
        return sum(is_bland(m) for m in foods) / len(foods)

    assert bland_share(1.0) > bland_share(0.0) + 0.2


def test_daily_habit_food_is_eaten_most_days_without_changing_anything_else():
    habit = replace(BASE, daily_foods=(("doi", "morning", 0.8),))
    with_doi = simulate(habit, MENU)
    days = sum(1 for d in with_doi if any(f.name == "doi" for f in d.eaten))  # the habit, or doi at another meal
    assert days > 0.8 * len(with_doi)
    base = simulate(BASE, MENU)
    assert [d.load for d in base] == [d.load for d in with_doi]  # no doi effect: the history is the same


def test_wrong_portions_change_the_log_not_what_was_eaten():
    clean = simulate(replace(BASE, portions=True), MENU)
    sim = simulate(replace(BASE, portions=True, portion_misreport_rate=0.4), MENU)
    assert [d.eaten for d in sim] == [d.eaten for d in clean]  # the same days were lived
    pairs = [(e.portion, f.portion) for d in sim for e, f in zip(d.eaten, d.foods)]
    wrong = sum(e != f for e, f in pairs)
    assert 0.3 * len(pairs) < wrong < 0.5 * len(pairs)
    assert {f for _, f in pairs} <= {0.6, 1.0, 1.5}
