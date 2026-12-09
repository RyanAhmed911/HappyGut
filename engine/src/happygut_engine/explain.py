"""Why was this day worse? (roadmap F6): one day's score, explained by this person's own model.

The per-person dose model (``dose_model``) is fitted on the whole diary. For the chosen day, each
food's and habit's part of the model's prediction is read off against the person's average day: a big
onion-and-garlic total adds points, a light day takes them away. Only factors the Pattern Finder links
to this person's worse days are offered as reasons (``linked``); everything else, and plain day-to-day
variation, is "not explained by the diary".

These are the model's reasons, read from a diary: "linked to", never "caused" (Constitution IV).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Collection, Mapping, Sequence

from . import dose_model
from .patterns import DayRecord, day_dose
from .vocab import Component, Level

USUAL_WINDOW = 14  # the person's usual score: the median of up to this many earlier days
MIN_USUAL_DAYS = 3
WORSE_BY = 2  # index points above usual that make a "worse day" (the Pattern Finder's worse_delta)
MIN_POINTS = 0.5  # a factor adding less than this is not offered as a reason
MAX_REASONS = 4
HIGH_SHARE = 0.8  # "a high day" for a food: at or above this person's 80th percentile day


@dataclass(frozen=True)
class Reason:
    factor: str  # food:<component> | sleep:late_night | stress:high | medication:missed_dose | period:<type>
    points: float  # index points the model adds for it, against this person's average day
    share: float  # of the day's rise above usual (or of the explained part, if that is larger)
    on_day: bool  # present on the day itself
    day_before: bool  # present the day before (symptoms often come the next day)
    dose: float | None = None  # food: the day's total (level x portion over every dish)
    dose_day_before: float | None = None
    high_dose: float | None = None  # food: this person's high-dose day


@dataclass(frozen=True)
class DayExplanation:
    day: date
    index: int | None
    usual: float | None  # median of the earlier days
    rise: float | None  # index - usual
    worse: bool
    enough_data: bool  # the model could be fitted (about 3 weeks of diary with foods)
    food_logged: bool
    reasons: tuple[Reason, ...]
    unexplained_share: float  # the part of the rise the linked factors don't account for


def usual_score(days: Sequence[DayRecord], day: date) -> tuple[float | None, int]:
    earlier = [r.index for r in sorted(days, key=lambda r: r.day) if r.day < day and r.index is not None]
    recent = earlier[-USUAL_WINDOW:]
    return (statistics.median(recent) if len(recent) >= MIN_USUAL_DAYS else None), len(recent)


def explain_day(days: Sequence[DayRecord], day: date, linked: Collection[str], ridge: float = 5.0,
                model: dose_model.Fitted | None = None, one_dish: Mapping[str, float] | None = None) -> DayExplanation:
    """Explain ``day``. ``linked``: the factors the Pattern Finder calls likely or possible for this person.
    Pass ``model`` to reuse a fit (it must have been fitted on ``days``).

    ``one_dish``: food links found from days with one dish high in the component (not from the day's total),
    with this person's typical rise on those days in index points. The dose model sees day totals, so a
    single rich dish can hide among them; when such a dish was eaten that day (or, at half weight, the day
    before), its typical rise is used if it is larger than the model's figure."""
    records = sorted(days, key=lambda r: r.day)
    rec = next((r for r in records if r.day == day), None)
    usual, _ = usual_score(records, day)
    index = rec.index if rec else None
    rise = None if index is None or usual is None else index - usual
    worse = rise is not None and rise >= WORSE_BY
    if rec is None or index is None:
        return DayExplanation(day, index, usual, rise, worse, False, False, (), 1.0)
    model = model or dose_model.fit_model(records, ridge)
    if model is None:
        return DayExplanation(day, index, usual, rise, worse, False, rec.has_food_log, (), 1.0)

    x = model.features(rec)
    parts = model.contributions(rec)
    nc = len(model.comps)
    habits = 2 * nc
    groups: list[tuple[str, float, bool, bool]] = []  # factor, points, on the day, the day before
    for i, c in enumerate(model.comps):
        groups.append((f"food:{c.value}", parts[i] + parts[i + nc], x[i] > 0, x[i + nc] > 0))
    groups.append(("sleep:late_night", parts[habits] + parts[habits + 1], x[habits] > 0, x[habits + 1] > 0))
    groups.append(("stress:high", parts[habits + 2] + parts[habits + 3], x[habits + 2] > 0, x[habits + 3] > 0))
    groups.append(("medication:missed_dose", parts[habits + 4], False, x[habits + 4] > 0))
    for kind in sorted(rec.period_types):
        groups.append((f"period:{kind}", parts[habits + 5], True, False))
        break  # one period feature: named after the day's period

    prev = model.by_day.get(day - timedelta(days=1))
    for factor, typical in (one_dish or {}).items():
        comp = Component(factor.split(":", 1)[1])
        on = rec.has_food_log and (rec.components.get(comp) or 0) >= Level.HIGH
        before = prev is not None and prev.has_food_log and (prev.components.get(comp) or 0) >= Level.HIGH
        if not (on or before) or typical <= 0:
            continue
        points = typical * (1.0 if on else dose_model.NEXT_DAY_WEIGHT)
        mine = next((g for g in groups if g[0] == factor), None)
        if mine is None:
            groups.append((factor, points, on, before))
        elif points > mine[1]:
            groups[groups.index(mine)] = (factor, points, on or mine[2], before or mine[3])
    shown = sorted(((f, p, on, before) for f, p, on, before in groups
                    if p >= MIN_POINTS and (on or before) and f in linked), key=lambda g: -g[1])[:MAX_REASONS]
    explained = sum(p for _, p, _, _ in shown)
    base = max(rise if rise and rise > 0 else 0.0, explained)
    reasons = []
    for factor, points, on, before in shown:
        extra: dict = {}
        if factor.startswith("food:"):
            comp = Component(factor.split(":", 1)[1])
            doses = sorted(day_dose(r, comp) for r, _ in model.rows)
            extra = {"dose": round(day_dose(rec, comp), 2) if rec.has_food_log else None,
                     "dose_day_before": round(day_dose(prev, comp), 2) if prev is not None and prev.has_food_log else None,
                     "high_dose": round(doses[int(HIGH_SHARE * (len(doses) - 1))], 2)}
        reasons.append(Reason(factor, round(points, 2), round(points / base, 3) if base else 0.0, on, before, **extra))
    unexplained = 1.0 - sum(r.share for r in reasons) if base else 1.0
    return DayExplanation(day, index, usual, round(rise, 2) if rise is not None else None, worse, True,
                          rec.has_food_log, tuple(reasons), round(max(0.0, unexplained), 3))
