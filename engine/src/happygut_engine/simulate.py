"""Simulated patients with known, injected patterns (spec 003 FR-027).

No public dataset has daily IBD diet, sleep and stress logs, so the Pattern Finder is
validated on simulated diaries where the truth is known: which food components, habits and
periods really raise this simulated person's symptoms. Everything produced here is
simulated data and must be flagged ``is_synthetic`` and labelled "simulated" where shown.

The model: each day has a hidden symptom load. It starts from a calm baseline, rises in
scripted flare windows, and gets a bump (with some probability) after each injected
factor. The load is then turned into diary answers, so the clinical index is computed
by the same code as for a real diary.

Real diaries are messier than that. The "realism" settings (all off by default, so existing
results don't change) add what goes wrong in practice:

- portions: each food is eaten as a small, normal or large portion;
- dose effects: a component bothers the person once the day's total dose passes a threshold, so
  medium-level foods (onion and garlic in most curries) can add up to a trigger;
- forgotten foods: eaten but not logged;
- wrong portions: a food is logged as a smaller or larger portion than was eaten;
- wrong blame: a food is marked as the culprit on a bad day it didn't cause, and foods the
  person already believes are bad get marked whether or not they were;
- selective logging: calm days are skipped more often than bad days;
- bland eating after a bad day (reverse causation: plain rice looks "protective").

All realism randomness comes from a second generator, so switching it off reproduces the
original diaries exactly.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import Mapping, Sequence

from .indices import DiaryItems
from .vocab import Component, Level

TIMES_OF_DAY = ("morning", "noon", "evening")


@dataclass(frozen=True)
class MenuItem:
    name: str
    components: Mapping[Component, Level]
    meals: frozenset[str] = frozenset(TIMES_OF_DAY)  # when it's normally eaten
    weight: float = 1.0
    rich: bool = False  # party / restaurant food, eaten less often


@dataclass(frozen=True)
class Effect:
    """A bump in symptom load after a factor, on the same day and (weaker) the next."""

    load: float
    probability: float = 0.75
    next_day: float = 0.4  # share of the load carried into the next day
    min_level: Level = Level.HIGH  # food effects: the level at which the component bothers this person
    # Food effects only: if set, the effect fires (at most once a day) when the day's total dose of the
    # component reaches this value, instead of when one dish reaches ``min_level``. Dose = sum over the
    # foods eaten of level (low 1, medium 2, high 3) x portion.
    dose: float | None = None


def day_dose(foods: Sequence[tuple["MenuItem", float]], component: Component) -> float:
    """Total dose of a component over a day's foods, as (menu item, portion) pairs."""
    return sum(int(item.components.get(component) or 0) * portion for item, portion in foods)


@dataclass(frozen=True)
class StressPeriod:
    type: str
    name: str
    start: int  # day offset
    end: int  # inclusive


@dataclass(frozen=True)
class SimConfig:
    days: int = 120
    seed: int = 11
    baseline_load: float = 1.0
    noise: float = 0.45
    flare_load: float = 5.2
    flare_windows: tuple[tuple[int, int], ...] = ()
    # Injected truth
    food_effects: Mapping[Component, Effect] = field(default_factory=dict)
    late_night_effect: Effect | None = None
    high_stress_effect: Effect | None = None
    period_effects: Mapping[str, Effect] = field(default_factory=dict)
    missed_dose_effect: Effect | None = None
    # Behaviour
    stress_periods: tuple[StressPeriod, ...] = ()
    late_night_rate: float = 0.10
    late_night_rate_in_period: float = 0.50
    rich_meal_rate: float = 0.16
    missed_dose_rate: float = 0.04
    missing_day_rate: float = 0.04
    keep_last_days_logged: int = 10
    reaction_mark_rate: float = 0.55  # how often the person marks the food that bothered them
    # Scripted events (day offset → ...), for a demo persona's recent days
    forced_late_nights: frozenset[int] = frozenset()
    forced_missed_doses: frozenset[int] = frozenset()
    forced_foods: Mapping[int, tuple[str, ...]] = field(default_factory=dict)  # evening meal items by name
    calm_days: frozenset[int] = frozenset()  # no random late nights, rich meals or missed doses
    # Realism (all off by default; see the module docstring)
    portions: bool = False  # small 0.6 / normal 1.0 / large 1.5 portions
    forget_food_rate: float = 0.0  # chance an eaten food is left out of the log
    portion_misreport_rate: float = 0.0  # chance a logged food's portion is recorded as another size
    false_blame_rate: float = 0.0  # on a bad day with no food effect, chance a logged food is marked anyway
    belief_foods: frozenset[str] = frozenset()  # dishes the person believes are bad for them
    belief_mark_rate: float = 0.0  # chance a believed-bad dish is marked when eaten and the day is a bit worse
    calm_day_skip_rate: float = 0.0  # extra chance a calm day is not logged
    bland_after_bad_rate: float = 0.0  # after a bad day, chance each meal is picked from bland dishes only
    bad_day_load: float = 3.0  # load at or above which a day counts as "bad" for the behaviours above
    realism_seed: int = 0  # added to ``seed`` for the second random generator
    # Daily habits: (dish, meal, chance per day), e.g. a cup of milk tea most mornings. Drawn from the
    # realism generator: without portions or dose effects the rest of the history is unchanged; with
    # them, the extra dish changes the day's totals and so the history from then on.
    daily_foods: tuple[tuple[str, str, float], ...] = ()
    # Whole-day menus (day offset -> (dish, meal) pairs, normal portions), e.g. the days of a planned food test.
    # They replace the day's random meals and daily habits.
    fixed_days: Mapping[int, tuple[tuple[str, str], ...]] = field(default_factory=dict)


PORTIONS = ((0.6, 0.25), (1.0, 0.55), (1.5, 0.20))  # (portion, probability)
BLAND_COMPONENTS = (Component.FAT, Component.CAPSAICIN_SPICE)


def is_bland(item: "MenuItem") -> bool:
    return all((item.components.get(c) or Level.NONE) <= Level.LOW for c in BLAND_COMPONENTS)


@dataclass(frozen=True)
class SimFood:
    name: str
    time_of_day: str
    reactions: tuple[str, ...] = ()
    portion: float = 1.0


@dataclass(frozen=True)
class SimDay:
    offset: int
    logged: bool
    foods: tuple[SimFood, ...]
    items: DiaryItems
    bedtime: str  # "HH:MM", the night before this day
    wake_time: str
    sleep_quality: str
    stress: int
    medication: str
    late_night: bool
    in_flare: bool
    load: float
    eaten: tuple[SimFood, ...] = ()  # the truth: everything eaten (``foods`` is what was logged)
    fired: tuple[str, ...] = ()  # the truth: injected factors that raised this day's load


def _clock(minutes: float) -> str:
    m = int(minutes) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def _items(load: float, rng: random.Random) -> DiaryItems:
    """Turn the hidden load into diary answers. The index comes out roughly equal to the load."""
    wellbeing = min(4, int(0.34 * load + 0.5))
    pain = min(3, int(0.28 * load + 0.5))
    liquid = int(max(0.0, 0.5 * load - 1.0) + 0.5)
    if liquid:
        stools = liquid
        bristol = 5 if load < 5 else 6 if load < 8 else 7
    else:
        stools = rng.choice((1, 1, 2))
        bristol = rng.choice((3, 4, 4))
    night = 1 if load >= 6.5 and stools >= 3 else 0
    urgency = "none" if load < 3 else "hurry" if load < 5.5 else "immediately"
    blood = "streaks" if load >= 6 and rng.random() < 0.5 else "none"  # never "a_lot": that is a red flag
    return DiaryItems(stools=stools, night_stools=night, bristol=bristol, blood=blood, urgency=urgency,
                      pain=pain, wellbeing=wellbeing)


def simulate(config: SimConfig, menu: Sequence[MenuItem]) -> list[SimDay]:
    rng = random.Random(config.seed)
    rr = random.Random(config.seed * 7919 + 104_729 + config.realism_seed)  # realism only (see docstring)
    rp = random.Random(config.seed * 6271 + 3_571 + config.realism_seed)  # wrong portions only: the days lived stay the same
    plain = [m for m in menu if not m.rich]
    bland = [m for m in plain if is_bland(m)]
    rich = [m for m in menu if m.rich]
    by_name = {m.name: m for m in menu}

    def pick(pool: Sequence[MenuItem], meal: str) -> MenuItem | None:
        options = [m for m in pool if meal in m.meals]
        return rng.choices(options, weights=[m.weight for m in options])[0] if options else None

    def period_types(d: int) -> set[str]:
        return {p.type for p in config.stress_periods if p.start <= d <= p.end}

    def portion() -> float:
        if not config.portions:
            return 1.0
        return rr.choices([p for p, _ in PORTIONS], weights=[w for _, w in PORTIONS])[0]

    carry = 0.0
    previous_bad = False
    out: list[SimDay] = []
    for d in range(config.days):
        in_period = period_types(d)
        calm = d in config.calm_days
        in_flare = any(a <= d <= b for a, b in config.flare_windows)

        # Behaviour
        late_rate = config.late_night_rate_in_period if in_period else config.late_night_rate
        late = d in config.forced_late_nights or (not calm and rng.random() < late_rate)
        missed = d in config.forced_missed_doses or (not calm and rng.random() < config.missed_dose_rate * (3 if in_period else 1))
        stress = 3 + (rng.random() < 0.5) if in_period else rng.choice((0, 1, 1, 1, 2, 2))
        if not in_period and not calm and rng.random() < 0.06:
            stress = 3

        meals: list[tuple[MenuItem, str]] = []
        fixed = config.fixed_days.get(d)
        for meal in TIMES_OF_DAY if fixed is None else ():
            item = None
            if meal == "evening" and d in config.forced_foods:
                for name in config.forced_foods[d]:
                    meals.append((by_name[name], meal))
                continue
            # After a bad day, people often eat plain food (reverse causation for the Pattern Finder).
            pool = plain
            if previous_bad and config.bland_after_bad_rate and bland and rr.random() < config.bland_after_bad_rate:
                pool = bland
            if pool is plain and meal != "morning" and not calm and rich and rng.random() < config.rich_meal_rate / 2:
                item = pick(rich, meal)
            item = item or pick(pool, meal) or pick(plain, meal)
            if item is not None:
                meals.append((item, meal))
            if meal != "morning" and plain and rng.random() < 0.55:  # a side dish
                side = pick(pool, meal) or pick(plain, meal)
                if side is not None and side.name not in {m.name for m, _ in meals}:
                    meals.append((side, meal))
        if fixed is not None:
            meals = [(by_name[name], meal) for name, meal in fixed]
        for name, meal, chance in config.daily_foods if fixed is None else ():
            if name in by_name and name not in {m.name for m, _ in meals} and rr.random() < chance:
                meals.append((by_name[name], meal))
        portions = [portion() for _ in meals] if fixed is None else [1.0] * len(meals)

        # Symptom load
        load = config.baseline_load + rng.gauss(0, config.noise) + carry
        carry = 0.0
        if in_flare:
            load += config.flare_load + rng.gauss(0, 0.6)

        def apply(effect: Effect | None) -> bool:
            nonlocal load, carry
            if effect is None or rng.random() >= effect.probability:
                return False
            load += effect.load
            carry += effect.load * effect.next_day
            return True

        bothered: set[str] = set()
        fired: list[str] = []
        fired_foods: set[Component] = set()
        eaten_pairs = [(m, p) for (m, _), p in zip(meals, portions)]
        for comp, effect in config.food_effects.items():  # dose effects: at most once a day, on the day's total
            if effect.dose is None or not eaten_pairs:
                continue
            if day_dose(eaten_pairs, comp) >= effect.dose and apply(effect):
                fired_foods.add(comp)
                fired.append(f"food:{comp.value}")
                top = max(eaten_pairs, key=lambda e: int(e[0].components.get(comp) or 0) * e[1])
                bothered.add(top[0].name)
        for item, _meal in meals:
            for comp, effect in config.food_effects.items():
                if effect.dose is not None:
                    continue
                level = item.components.get(comp)
                if level is not None and level >= effect.min_level and comp not in fired_foods:
                    if apply(effect):
                        fired_foods.add(comp)
                        fired.append(f"food:{comp.value}")
                        bothered.add(item.name)
        if late and apply(config.late_night_effect):
            fired.append("sleep:late_night")
        if stress >= 3 and apply(config.high_stress_effect):
            fired.append("stress:high")
        for kind in in_period:
            if apply(config.period_effects.get(kind)):
                fired.append(f"period:{kind}")
        if missed and apply(config.missed_dose_effect):
            fired.append("medication:missed_dose")
        load = max(0.0, load)
        bad = load >= config.bad_day_load

        eaten = tuple(
            SimFood(item.name, meal,
                    (rng.choice(("stomach_ache", "bloating", "urgency")),)
                    if item.name in bothered and rng.random() < config.reaction_mark_rate else (),
                    portion=p)
            for (item, meal), p in zip(meals, portions)
        )

        # What reaches the diary: forgotten foods, beliefs and wrong blame
        foods = eaten
        if config.forget_food_rate:
            foods = tuple(f for f in foods if rr.random() >= config.forget_food_rate)
        if config.portion_misreport_rate:
            foods = tuple(replace(f, portion=rp.choice([p for p, _ in PORTIONS if p != f.portion]))
                          if rp.random() < config.portion_misreport_rate else f for f in foods)
        if config.belief_foods and config.belief_mark_rate and load >= config.baseline_load + 1.0:
            foods = tuple(replace(f, reactions=f.reactions or ("stomach_ache",))
                          if f.name in config.belief_foods and rr.random() < config.belief_mark_rate else f
                          for f in foods)
        if (config.false_blame_rate and bad and not fired_foods and foods
                and not any(f.reactions for f in foods) and rr.random() < config.false_blame_rate):
            k = rr.randrange(len(foods))
            blamed = (rr.choice(("stomach_ache", "bloating", "urgency")),)
            foods = tuple(replace(f, reactions=blamed) if i == k else f for i, f in enumerate(foods))

        # Sleep the night before this day
        bed = (25 * 60 + 15 + rng.uniform(0, 110)) if late else (23 * 60 + 20 + rng.gauss(0, 22))
        hours = rng.uniform(5.0, 6.4) if late else rng.gauss(7.4, 0.5)
        quality = "poor" if late and rng.random() < 0.6 else rng.choice(("good", "good", "ok", "ok", "poor") if in_flare
                                                                        else ("good", "good", "ok"))

        keep = d >= config.days - config.keep_last_days_logged
        logged = keep or rng.random() >= config.missing_day_rate
        if logged and not keep and not bad and config.calm_day_skip_rate and rr.random() < config.calm_day_skip_rate:
            logged = False
        out.append(SimDay(
            offset=d, logged=logged, foods=foods, items=_items(load, rng), bedtime=_clock(bed),
            wake_time=_clock(bed + hours * 60), sleep_quality=quality, stress=int(stress),
            medication="missed" if missed else "taken", late_night=late, in_flare=in_flare, load=round(load, 2),
            eaten=eaten, fired=tuple(fired),
        ))
        previous_bad = bad
    return out
