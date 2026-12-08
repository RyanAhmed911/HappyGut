"""Flare Pattern Finder: which foods and habits are linked to this person's worse days.

A Bayesian N-of-1 comparison (spec 003 FR-013 to FR-016). For each factor we compare how
often a "worse day" follows days with the factor against days without it, inside the
factor's time window. Both rates get Beta posteriors; the link probability is
P(rate after the factor > rate without it + a minimum difference), by seeded Monte Carlo
so results repeat.

Results are patterns ("linked to", "likely contributor"), never proven causes
(Constitution IV). Only food-component results feed the meal verdict.
"""

from __future__ import annotations

import random
import statistics
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Mapping, Sequence

from . import dose_model
from .models import PersonalEvidence
from .vocab import Component, Level

LIKELY, POSSIBLE, NOT_LINKED, NOT_ENOUGH = "likely_contributor", "possible", "not_linked", "not_enough_data"
DAY_TOTAL_POSSIBLE_CAP = 0.75  # p_trigger handed to the verdict for a day-total link that isn't "likely"

# Factor ids. Food components use "food:<component>"; stressful periods use "period:<type>".
LATE_NIGHT, SHORT_SLEEP, POOR_SLEEP = "sleep:late_night", "sleep:short", "sleep:poor_quality"
HIGH_STRESS, MISSED_DOSE = "stress:high", "medication:missed_dose"
PERIOD_TYPES = ("exam", "work", "family", "fasting", "travel", "menstruation", "other")


@dataclass(frozen=True)
class PatternConfig:
    version: str = "patterns-v0.1"
    worse_delta: int = 2  # index points above the person's own recent median
    median_window: int = 14
    min_exposures: int = 3
    min_baseline_days: int = 7
    # "Linked" means worse days follow at least this much more often (in rate), not just "more often":
    # with a dozen factors, tiny differences would otherwise produce false alarms (spec 003 SC-003).
    min_rate_difference: float = 0.10
    overlap_max_prevalence: float = 0.5  # a factor present on most days overlaps everything; don't report it
    likely_above: float = 0.8
    not_linked_below: float = 0.5
    overlap_above: float = 0.7
    # Only high levels count as a food exposure: in Bangladeshi cooking, medium fat, onion / garlic
    # and spice are in most dishes, so "medium or above" is true nearly every day and says nothing.
    food_min_level: Level = Level.HIGH
    short_sleep_hours: float = 6.0
    high_stress_at: int = 3
    # Days after the exposure day in which a worse day counts (0 = the same day).
    windows: Mapping[str, tuple[int, ...]] = field(default_factory=lambda: {
        "food": (0, 1),  # 6-48 h after eating: the same day and the next
        "sleep": (0, 1),  # the day after the night, and the next
        "stress": (0, 1, 2),
        "period": (0, 1),
        "medication": (1, 2, 3),
    })
    prior: tuple[float, float] = (1.0, 3.0)
    baseline_prior: tuple[float, float] = (1.0, 1.0)
    samples: int = 20_000
    seed: int = 7
    # v0.2 settings (the defaults keep v0.1's behaviour; see PATTERNS_V02).
    # A "bothered me" mark counts as a worse day by itself (v0.1), or only symptom scores decide (v0.2):
    # people often blame the wrong food, and those marks would then prove themselves.
    reaction_is_worse_day: bool = True
    min_exposures_likely: int = 0  # 0 = same as min_exposures
    # How food links are found.
    # "count" (v0.1): the worse-day comparison above, on days with one dish high in the component.
    # "count+dose" (v0.2): two detectors, and the stronger finding is reported:
    #   one strong dish: the same comparison (marks ignored, stricter: food_count_likely_above), and
    #   the day's total: the per-person dose model in ``dose_model``, which fits every food and habit
    #   together on the symptom index, so several medium dishes add up and a late night or an exam
    #   week isn't blamed on the food. Its counts (the person's top-third vs bottom-third dose days)
    #   are reported to explain the result.
    food_method: str = "count"
    food_count_likely_above: float = 0.8
    ridge: float = 5.0
    min_effect: float = 0.5  # index points, high-dose day vs low-dose day
    dose_likely_above: float = 0.95
    # Below this the dose model gives no opinion (the one-strong-dish result stands): a regression that
    # is 60% sure of a half-point effect shouldn't turn a dish amber in the meal check.
    dose_possible_above: float = 0.8
    dose_top_share: float = 1 / 3
    dose_bottom_share: float = 1 / 3


PATTERNS_V02 = PatternConfig(
    version="patterns-v0.2", reaction_is_worse_day=False, food_method="count+dose", min_exposures_likely=5,
    food_count_likely_above=0.9,
)


DEFAULT_PATTERN_CONFIG = PatternConfig()


@dataclass(frozen=True)
class DayRecord:
    """One diary day. ``None`` means the answer was skipped (left out of that analysis)."""

    day: date
    index: int | None = None
    food_reaction: bool = False
    components: Mapping[Component, Level] = field(default_factory=dict)  # highest level eaten that day
    # The day's total of each component: level (low 1, medium 2, high 3) x portion, over every dish.
    # Empty = work it out from ``components`` (one normal portion of the strongest dish).
    doses: Mapping[Component, float] = field(default_factory=dict)
    has_food_log: bool = True
    late_night: bool | None = None
    sleep_hours: float | None = None
    sleep_quality: str | None = None  # good | ok | poor
    stress: int | None = None
    period_types: frozenset[str] = frozenset()
    medication: str | None = None  # taken | missed | na
    period_kind: str | None = None  # remission | flare | settling


@dataclass(frozen=True)
class PatternResult:
    factor: str
    group: str  # food | sleep | stress | period | medication
    window_days: tuple[int, ...]
    exposures: int
    hits: int
    baseline_days: int
    baseline_hits: int
    exposed_rate: float
    baseline_rate: float
    probability: float  # P(rate after the factor > rate without it + min_rate_difference)
    ci_low: float
    ci_high: float
    label: str
    overlaps_with: tuple[str, ...] = ()
    # Food, v0.2: which detector the result comes from: "one_dish" (days with a dish high in it) or
    # "day_total" (the person's high-total days vs low-total days). Empty for v0.1 and habits.
    basis: str = ""

    def to_personal_evidence(self, min_level: Level = Level.HIGH) -> PersonalEvidence | None:
        if self.group != "food":
            return None
        p_trigger = self.probability
        if self.basis == "day_total":
            # (The verdict applies personal evidence from one level below min_level, so a medium dish
            # already counts towards a day-total link.) The dose model is only "likely" from 95%; below that its probability must not weigh in the
            # meal check like a likely link does (the verdict reads p_trigger on the count scale).
            if self.label != LIKELY:
                p_trigger = min(p_trigger, DAY_TOTAL_POSSIBLE_CAP)
        return PersonalEvidence(
            component=Component(self.factor.split(":", 1)[1]),
            p_trigger=p_trigger, exposures=self.exposures, ci_low=self.ci_low, ci_high=self.ci_high,
            min_level=min_level,
        )


# ---------------------------------------------------------------- worse days

def worse_days(days: Sequence[DayRecord], config: PatternConfig = DEFAULT_PATTERN_CONFIG) -> set[date]:
    """Days whose index is well above the person's own recent median, or with a food reaction."""
    out: set[date] = set()
    history: list[int] = []
    for rec in sorted(days, key=lambda r: r.day):
        if rec.food_reaction and config.reaction_is_worse_day:
            out.add(rec.day)
        if rec.index is not None:
            recent = history[-config.median_window:]
            if len(recent) >= 3 and rec.index >= statistics.median(recent) + config.worse_delta:
                out.add(rec.day)
            history.append(rec.index)
    return out


# ---------------------------------------------------------------- factors

def day_dose(rec: DayRecord, component: Component) -> float:
    if rec.doses:
        return float(rec.doses.get(component, 0.0))
    return float(int(rec.components.get(component) or 0))


def dose_cutoffs(days: Sequence[DayRecord], config: PatternConfig) -> dict[Component, tuple[float, float]]:
    """This person's own (low, high) daily-dose cut-offs per component, from their logged days."""
    out = {}
    logged = [r for r in days if r.has_food_log]
    for c in Component:
        doses = sorted(day_dose(r, c) for r in logged)
        if not doses:
            continue
        high = doses[min(len(doses) - 1, int((1 - config.dose_top_share) * len(doses)))]
        low = doses[max(0, int(config.dose_bottom_share * len(doses)) - 1)]
        out[c] = (low, high)
    return out


def exposure(rec: DayRecord, factor: str, config: PatternConfig,
             cutoffs: Mapping[Component, tuple[float, float]] | None = None) -> bool | None:
    """True / False, or None when the day can't be used for this factor.

    Food: with ``cutoffs`` (from ``dose_cutoffs``), a day is exposed when the day's total is in the
    person's top share and unexposed when in their bottom share (middling days are left out);
    without, when one dish has the component at ``food_min_level``.
    """
    group, _, name = factor.partition(":")
    if group == "food":
        if not rec.has_food_log:
            return None
        if cutoffs is not None:
            comp = Component(name)
            low, high = (cutoffs or {}).get(comp, (0.0, 0.0))
            dose = day_dose(rec, comp)
            if dose > 0 and dose >= high:
                return True
            if dose <= low or (dose == 0 and high > 0):
                return False
            return None  # a middling day: neither clearly high nor clearly low
        level = rec.components.get(Component(name))
        return level is not None and level >= config.food_min_level
    if factor == LATE_NIGHT:
        return rec.late_night
    if factor == SHORT_SLEEP:
        return None if rec.sleep_hours is None else rec.sleep_hours < config.short_sleep_hours
    if factor == POOR_SLEEP:
        return None if rec.sleep_quality is None else rec.sleep_quality == "poor"
    if factor == HIGH_STRESS:
        return None if rec.stress is None else rec.stress >= config.high_stress_at
    if group == "period":
        return name in rec.period_types
    if factor == MISSED_DOSE:
        return None if rec.medication in (None, "na") else rec.medication == "missed"
    raise ValueError(f"unknown factor: {factor}")


def all_factors() -> list[str]:
    return ([f"food:{c.value}" for c in Component]
            + [LATE_NIGHT, SHORT_SLEEP, POOR_SLEEP, HIGH_STRESS]
            + [f"period:{t}" for t in PERIOD_TYPES] + [MISSED_DOSE])


def _posterior(hits: int, n: int, b_hits: int, b_n: int, config: PatternConfig) -> tuple[float, float, float, float, float]:
    a_e, b_e = config.prior[0] + hits, config.prior[1] + (n - hits)
    a_b, b_b = config.baseline_prior[0] + b_hits, config.baseline_prior[1] + (b_n - b_hits)
    rng = random.Random(config.seed)
    draws, above = [], 0
    for _ in range(config.samples):
        e, b = rng.betavariate(a_e, b_e), rng.betavariate(a_b, b_b)
        draws.append(e)
        above += e > b + config.min_rate_difference
    draws.sort()
    return (a_e / (a_e + b_e), a_b / (a_b + b_b), above / config.samples,
            draws[int(0.05 * config.samples)], draws[int(0.95 * config.samples) - 1])


def _label(exposures: int, baseline_days: int, probability: float, config: PatternConfig) -> str:
    # Too few exposures, or (a factor present almost every day) too few days without it to compare.
    if exposures < config.min_exposures or baseline_days < config.min_baseline_days:
        return NOT_ENOUGH
    if probability > config.likely_above:
        return LIKELY if exposures >= config.min_exposures_likely else POSSIBLE
    if probability < config.not_linked_below:
        return NOT_LINKED
    return POSSIBLE


def find_patterns(
    days: Sequence[DayRecord],
    scope: str | None = None,
    factors: Sequence[str] | None = None,
    config: PatternConfig = DEFAULT_PATTERN_CONFIG,
) -> list[PatternResult]:
    """Analyse every factor the person has been exposed to at least once.

    ``scope``: None for all days, or "remission" / "flare" to use only days of that period
    kind as exposure days (worse days are still judged against the whole history).
    Results are sorted: likely contributors first, then by link probability.
    """
    records = sorted(days, key=lambda r: r.day)
    worse = worse_days(records, config)
    logged = {r.day for r in records if r.index is not None or (r.food_reaction and config.reaction_is_worse_day)}
    in_scope = [r for r in records if scope is None or r.period_kind == scope]
    two_detectors = config.food_method == "count+dose"
    cutoffs = dose_cutoffs(records, config) if two_detectors else None
    model = dose_model.fit(in_scope, config.ridge) if two_detectors else {}
    count_config = replace(config, likely_above=config.food_count_likely_above) if two_detectors else config
    dose_config = replace(config, likely_above=config.dose_likely_above)
    rank = {LIKELY: 0, POSSIBLE: 1, NOT_LINKED: 2, NOT_ENOUGH: 3}

    def compare(factor: str, window: tuple[int, ...], day_cutoffs) -> tuple[list[bool], list[bool], set[date]]:
        exposed: list[bool] = []
        unexposed: list[bool] = []
        on_days: set[date] = set()
        for rec in in_scope:
            state = exposure(rec, factor, config, day_cutoffs)
            if state is None:
                continue
            followers = [f for f in (rec.day + timedelta(days=o) for o in window) if f in logged]
            if not followers:
                continue  # nothing was logged in the window: outcome unknown, not "fine"
            followed = any(f in worse for f in followers)
            if state:
                exposed.append(followed)
                on_days.add(rec.day)
            else:
                unexposed.append(followed)
        return exposed, unexposed, on_days

    exposure_days: dict[str, set[date]] = {}
    results: list[PatternResult] = []
    for factor in factors or all_factors():
        group = factor.split(":", 1)[0]
        window = config.windows[group]
        exposed, unexposed, on_days = compare(factor, window, None)
        basis = ""
        e_rate = b_rate = p = lo = hi = 0.0
        label = NOT_ENOUGH
        if exposed:
            e_rate, b_rate, p, lo, hi = _posterior(sum(exposed), len(exposed), sum(unexposed), len(unexposed), config)
            label = _label(len(exposed), len(unexposed), p, count_config if group == "food" else config)
            basis = "one_dish" if two_detectors and group == "food" else ""
        if two_detectors and group == "food":
            fitted = model.get(Component(factor.split(":", 1)[1]))
            if fitted is not None:
                p_dose = fitted.probability_above(config.min_effect)
                d_exp, d_unexp, d_days = compare(factor, window, cutoffs)
                dose_label: str | None = _label(fitted.high_days, len(d_unexp), p_dose, dose_config)
                # The person's own high-dose days must also have been worse more often than their low-dose days.
                worse_more_often = bool(d_exp) and sum(d_exp) / len(d_exp) > sum(d_unexp) / max(1, len(d_unexp))
                if dose_label == LIKELY and not worse_more_often:
                    dose_label = POSSIBLE
                if dose_label == POSSIBLE and (p_dose <= config.dose_possible_above or not worse_more_often):
                    dose_label = None
                if dose_label is not None and d_exp and (not exposed or (rank[dose_label], -p_dose) < (rank[label], -p)):
                    exposed, unexposed, on_days, basis, label = d_exp, d_unexp, d_days, "day_total", dose_label
                    e_rate, b_rate, _, lo, hi = _posterior(sum(exposed), len(exposed), sum(unexposed),
                                                           len(unexposed), config)
                    p = p_dose
        if not exposed:
            continue
        exposure_days[factor] = on_days
        results.append(PatternResult(
            factor=factor, group=group, window_days=tuple(window),
            exposures=len(exposed), hits=sum(exposed), baseline_days=len(unexposed), baseline_hits=sum(unexposed),
            exposed_rate=round(e_rate, 4), baseline_rate=round(b_rate, 4), probability=round(p, 4),
            ci_low=round(lo, 4), ci_high=round(hi, 4), label=label, basis=basis,
        ))

    # Overlap: most of A's exposure days are also B's (late nights during exams).
    total_days = max(1, len({rec.day for rec in in_scope}))
    with_overlap = []
    for r in results:
        mine = exposure_days[r.factor]
        over = tuple(
            other.factor for other in results
            if other.factor != r.factor and len(mine) >= config.min_exposures
            and len(exposure_days[other.factor]) / total_days <= config.overlap_max_prevalence
            and len(mine & exposure_days[other.factor]) / len(mine) > config.overlap_above
        )
        with_overlap.append(PatternResult(**{**r.__dict__, "overlaps_with": over}))

    order = {LIKELY: 0, POSSIBLE: 1, NOT_LINKED: 2, NOT_ENOUGH: 3}
    with_overlap.sort(key=lambda r: (order[r.label], -r.probability, -r.exposures, r.factor))
    return with_overlap


def personal_evidence(
    results: Sequence[PatternResult], config: PatternConfig = DEFAULT_PATTERN_CONFIG,
) -> dict[Component, PersonalEvidence]:
    """Food-component results in the form the verdict engine takes (spec 003 FR-020)."""
    out = {}
    for r in results:
        ev = r.to_personal_evidence(config.food_min_level)
        if ev is not None:
            out[ev.component] = ev
    return out
