"""Story mode (roadmap F5): what the Pattern Finder knew after each week of a diary.

The Pattern Finder is rerun on the diary up to the end of week 2, 4, 6 ... and on the whole diary,
exactly as the app would have run it on that day. Nothing is changed or tuned for the replay, so the
story shows the honest pace of learning from a diary (and, for a simulated person, can be compared
with the truth that was injected).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Sequence

from .patterns import DEFAULT_PATTERN_CONFIG, DayRecord, PatternConfig, PatternResult, find_patterns

STEP_WEEKS = 2
MIN_DAYS = 14
STEP_SAMPLES = 5_000


@dataclass(frozen=True)
class StoryStep:
    week: int  # weeks of diary covered (the last step may be a part week: rounded up)
    until: date  # the last day included
    days_logged: int
    results: tuple[PatternResult, ...]  # empty when there were fewer than ``min_days`` logged days
    enough_data: bool
    is_now: bool = False


def story(days: Sequence[DayRecord], config: PatternConfig = DEFAULT_PATTERN_CONFIG, step_weeks: int = STEP_WEEKS,
          min_days: int = MIN_DAYS, step_samples: int | None = STEP_SAMPLES,
          final: Sequence[PatternResult] | None = None) -> list[StoryStep]:
    """One step every ``step_weeks`` weeks from the first diary day, then one for the whole diary.

    ``step_samples``: Monte Carlo draws for the earlier steps (fewer than the app's 20,000 keeps the replay
    quick; a link's probability then moves by about half a percentage point at most). ``final``: the app's
    own results on the whole diary, reused for the last step so it matches the Patterns page exactly."""
    step_config = replace(config, samples=step_samples) if step_samples else config
    records = sorted(days, key=lambda r: r.day)
    if not records:
        return []
    first, last = records[0].day, records[-1].day
    span_weeks = -(-((last - first).days + 1) // 7)  # rounded up
    ends = [(w, first + timedelta(days=7 * w - 1)) for w in range(step_weeks, span_weeks, step_weeks)]
    ends = [(w, d) for w, d in ends if d < last] + [(span_weeks, last)]
    out = []
    for i, (week, until) in enumerate(ends):
        upto = [r for r in records if r.day <= until]
        enough = len(upto) >= min_days
        last = i == len(ends) - 1
        if not enough:
            results: tuple[PatternResult, ...] = ()
        elif last and final is not None:
            results = tuple(final)
        else:
            results = tuple(find_patterns(upto, config=config if last else step_config))
        out.append(StoryStep(week, until, len(upto), results, enough, is_now=last))
    return out
