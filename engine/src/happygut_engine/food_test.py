"""3-day food test, simple version (roadmap F7): check a "likely" or "possible" food link on purpose.

A diary only shows what happened to be eaten, and foods come together (onion and garlic are in most
curries), so a link from a diary is a pattern, not proof. A short planned test is the next step:

    days 1-3  "more":    the person's usual meals, with dishes that bring the day's total of the
                         component up step by step: one of their high days (80th percentile), a higher
                         day (90th), then the most they ate in one day in their diary. Rising amounts
                         over the challenge days follow how FODMAP reintroduction is usually done, and
                         never go past what the person already eats
    days 4-6  "without": the person's usual meals, with dishes low in the component

The symptom index of days 1-3 is compared with days 5-6. Day 4 is not scored: symptoms from day 3's
food can still show on day 4 (the Pattern Finder's food window is the same day and the next).

The result is "linked" when the "more" days were clearly worse, "not linked" when they clearly were
not, and "unclear" otherwise (repeat the test). The cut-offs use the person's own day-to-day spread
of scores, so a person whose score jumps around needs a bigger difference.

This is a planned check with the person's own dishes, not a medical food challenge. The app only
offers it outside a flare, never for the fibre / skins-seeds-nuts rules in stricturing Crohn's, and
always with "talk to your doctor or dietitian first" and stop rules (enforced by the API).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, replace
from typing import Collection, Mapping, Sequence

from . import dose_model
from .patterns import DayRecord, day_dose
from .simulate import MenuItem, SimConfig, SimDay, simulate
from .vocab import Component, Level

MORE_DAYS = 3
WITHOUT_DAYS = 3
UNSCORED = (4,)  # day numbers (1-6) not scored
MIN_EFFECT = 1.0  # index points: a difference smaller than this doesn't matter in daily life
LINKED_ABOVE = 0.8  # P(true difference > MIN_EFFECT)
NOT_LINKED_BELOW = 0.3
MIN_NOISE_SD = 0.7
HIGH_SHARE = 0.8  # the "more" days aim at this person's 80th percentile day total ...
STEP_SHARES = (0.8, 0.9, 1.0)  # ... rising to their 90th percentile and their biggest day
MAX_CARRIERS_PER_MEAL = 3
LEAD_IN_DAYS = 2  # calm, ordinary days before day 1
MEALS = ("morning", "noon", "evening")
LINKED, NOT_LINKED, UNCLEAR, INCOMPLETE = "linked", "not_linked", "unclear", "incomplete"


@dataclass(frozen=True)
class Dish:
    """A dish from the person's own diary."""

    dish_id: str
    meals: frozenset[str]  # when they eat it
    components: Mapping[Component, Level]
    times: int  # how often it is in the diary


@dataclass(frozen=True)
class TestDay:
    number: int  # 1-6
    phase: str  # more | without
    foods: tuple[tuple[str, str], ...]  # (dish id, meal)
    dose: float  # the day's total of the component, normal portions
    scored: bool


@dataclass(frozen=True)
class FoodTestPlan:
    component: Component
    basis: str  # day_total | one_dish
    target_high: float  # the person's high-day total (day 1's aim; days 2 and 3 aim higher, see ``steps``)
    target_low: float  # the person's low-day total
    days: tuple[TestDay, ...]
    steps: tuple[float, ...] = ()  # each "more" day's aim for the day's total


@dataclass(frozen=True)
class FoodTestResult:
    outcome: str  # linked | not_linked | unclear | incomplete
    more_average: float | None
    without_average: float | None
    difference: float | None
    probability: float | None  # P(true difference > MIN_EFFECT)
    noise_sd: float


def _level(dish: Dish, component: Component) -> int:
    return int(dish.components.get(component) or 0)


def targets(records: Sequence[DayRecord], component: Component) -> tuple[float, float]:
    """(low, high): this person's 20th and 80th percentile day totals of the component."""
    doses = sorted(day_dose(r, component) for r in records if r.has_food_log)
    if not doses:
        return 0.0, 0.0
    return doses[int(0.2 * (len(doses) - 1))], doses[int(HIGH_SHARE * (len(doses) - 1))]


def step_targets(records: Sequence[DayRecord], component: Component) -> tuple[float, ...]:
    """The "more" days' aims: this person's 80th and 90th percentile day totals, then their biggest day."""
    doses = sorted(day_dose(r, component) for r in records if r.has_food_log)
    if not doses:
        return tuple(0.0 for _ in STEP_SHARES)
    return tuple(doses[int(q * (len(doses) - 1))] for q in STEP_SHARES)


def make_plan(records: Sequence[DayRecord], dishes: Sequence[Dish], component: Component, basis: str = "day_total",
              hold_low: Collection[Component] = ()) -> FoodTestPlan | None:
    """Six days of the person's own dishes. None when their diary has no dish that carries the component.

    ``basis``: how the link was found. "day_total": the "more" days bring the day's total up to one of the
    person's high days; "one_dish": each "more" day has one dish high in the component (as on the days
    the link was found).
    ``hold_low``: the person's other linked food components. Every test day keeps them low where the
    person's dishes allow, so the "more" days don't also carry another suspect (onion and garlic come
    with lentils; a rich dish brings fat and spice).
    """
    low, high = targets(records, component)
    steps = step_targets(records, component)
    hold = [c for c in hold_low if c != component]

    def others(d: Dish) -> int:
        return sum(_level(d, c) for c in hold)

    def clean(pool: list[Dish]) -> list[Dish]:
        """Dishes low in the other suspects; if none, the ones with the least of them."""
        strict = [d for d in pool if all(_level(d, c) <= Level.LOW for c in hold)]
        if strict:
            return strict
        least = min((others(d) for d in pool), default=0)
        return [d for d in pool if others(d) == least]

    by_times = sorted(dishes, key=lambda d: (-d.times, d.dish_id))
    need = Level.HIGH if basis == "one_dish" else Level.MEDIUM
    carriers = clean([d for d in by_times if _level(d, component) >= need])
    if not carriers and basis == "one_dish":
        basis, carriers = "day_total", clean([d for d in by_times if _level(d, component) >= Level.MEDIUM])
    plain = [d for d in by_times if _level(d, component) <= Level.LOW and all(_level(d, c) <= Level.LOW for c in hold)]
    if not carriers or not plain or (basis == "day_total" and high <= 0):
        return None
    per_meal = 1 if basis == "one_dish" else MAX_CARRIERS_PER_MEAL

    def options(pool: list[Dish], meal: str, used: set[str]) -> list[Dish]:
        return [d for d in pool if meal in d.meals and d.dish_id not in used]

    days: list[TestDay] = []
    for n in range(1, MORE_DAYS + WITHOUT_DAYS + 1):
        more = n <= MORE_DAYS
        k = n - 1  # rotate through the person's dishes so the days differ
        aim = steps[min(k, len(steps) - 1)] if more else low
        foods: list[tuple[str, str]] = []
        dose = 0.0
        used: set[str] = set()
        carried = False
        for meal in MEALS:
            # The meal's base, without the component: the dish they eat most at that meal (rice, roti, tea ...).
            base = options(plain, meal, used)
            if base:
                foods.append((base[0].dish_id, meal))
                used.add(base[0].dish_id)
                dose += _level(base[0], component)
            if meal == "morning" and not (more and all(d.meals == {"morning"} for d in carriers)):
                continue  # the test dish goes with lunch or dinner, unless it's only a morning food (tea, coffee)
            pool = carriers if more else plain
            for i in range(per_meal):
                if more and (carried if basis == "one_dish" else dose >= aim):
                    break
                choice = options(pool, meal, used)
                if not choice:
                    break
                d = choice[(k + i) % len(choice)]
                if not more and dose + _level(d, component) > low:
                    continue
                foods.append((d.dish_id, meal))
                used.add(d.dish_id)
                dose += _level(d, component)
                carried = carried or more
        days.append(TestDay(n, "more" if more else "without", tuple(foods), dose, n not in UNSCORED))
    if any(not d.foods for d in days) or not all(any(f in {c.dish_id for c in carriers} for f, _ in d.foods)
                                                 for d in days if d.phase == "more"):
        return None
    return FoodTestPlan(component=component, basis=basis, target_high=high, target_low=low, days=tuple(days),
                        steps=steps if basis == "day_total" else ())


def _robust_sd(values: Sequence[float]) -> float:
    centre = statistics.median(values)
    return 1.4826 * statistics.median(abs(v - centre) for v in values)


def noise_sd(records: Sequence[DayRecord]) -> float:
    """How much this person's score moves from day to day for no reason the diary shows, outside flares: the
    spread of what their own dose model (foods and habits together) leaves unexplained. Without enough
    diary for the model, the spread of their score around its recent median. Both use the median absolute
    deviation, so a few very bad days don't count as everyday noise."""
    model = dose_model.fit_model(records)
    if model is not None:
        left = [y - model.y_mean - sum(model.contributions(r)) for r, y in model.rows if r.period_kind != "flare"]
        if len(left) >= 10:
            return round(max(MIN_NOISE_SD, _robust_sd(left)), 3)
    history: list[int] = []
    gaps: list[float] = []
    for r in sorted(records, key=lambda r: r.day):
        if r.index is None:
            continue
        if len(history) >= 5 and r.period_kind != "flare":
            gaps.append(r.index - statistics.median(history[-14:]))
        history.append(r.index)
    if len(gaps) < 5:
        return 1.5  # too little to tell: assume a lot of spread, so the test asks for a clear difference
    return round(max(MIN_NOISE_SD, _robust_sd(gaps)), 3)


def score(plan: FoodTestPlan, indices: Mapping[int, int | None], spread: float) -> FoodTestResult:
    """``indices``: day number (1-6) -> that day's symptom index (None if not logged)."""
    more = [v for d in plan.days if d.phase == "more" and d.scored and (v := indices.get(d.number)) is not None]
    without = [v for d in plan.days if d.phase == "without" and d.scored and (v := indices.get(d.number)) is not None]
    if len(more) < 2 or len(without) < 1:
        return FoodTestResult(INCOMPLETE, None, None, None, None, spread)
    a, b = statistics.mean(more), statistics.mean(without)
    diff = a - b
    se = spread * math.sqrt(1 / len(more) + 1 / len(without))
    p = 1 - 0.5 * (1 + math.erf((MIN_EFFECT - diff) / (se * math.sqrt(2))))
    outcome = LINKED if p >= LINKED_ABOVE else NOT_LINKED if p <= NOT_LINKED_BELOW else UNCLEAR
    return FoodTestResult(outcome, round(a, 2), round(b, 2), round(diff, 2), round(p, 3), spread)


def simulate_test(config: SimConfig, menu: Sequence[MenuItem], plan: FoodTestPlan) -> list[SimDay]:
    """The six test days for a simulated person, after their diary ends and two calm, ordinary days: the same
    hidden truth, the plan's meals in normal portions, and calm days (no random late nights, rich meals or
    missed doses), as the plan asks. Simulated data: label it so wherever it is shown."""
    start = config.days + LEAD_IN_DAYS  # the plan asks to start after a couple of calm, ordinary days
    fixed = {start + d.number - 1: d.foods for d in plan.days}
    end = start + len(plan.days)
    sim = simulate(replace(config, days=end, fixed_days={**config.fixed_days, **fixed},
                           calm_days=config.calm_days | frozenset(range(config.days, end)),
                           keep_last_days_logged=max(config.keep_last_days_logged, end - config.days)), menu)
    return sim[start:]
