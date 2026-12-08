"""Food dose model (patterns-v0.2): how much worse this person's days are when they eat more of a component.

One small Bayesian linear regression per person, refitted on their whole diary:

    symptom index today - their own recent median
        = sum over components of  b_c x (dose today) + b'_c x (dose yesterday)
        + habits (late night today / yesterday, high stress today / yesterday,
          a missed dose in the last 3 days, a stressful period)  + noise

* Dose = level (low 1, medium 2, high 3) x portion, summed over every dish of the day, so two
  medium onion-and-garlic dishes count more than one, and a big plate more than a small one.
* All components and habits are fitted together, so a late night or an exam week is not blamed
  on the food eaten that day, and foods eaten together share the credit.
* "Bothered me" marks are not used at all: only symptom scores decide (marks are often wrong).
* The ridge prior (every effect starts at "no effect") keeps small samples from producing big claims.

For each component the result is the effect of a high-dose day (the person's 80th percentile)
against a low-dose day (20th percentile), in index points, counting yesterday's dose at half
weight (symptoms often come the next day), and P(effect > ``min_effect``) from the normal posterior.
Pure Python: the system is about 30 x 30.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Sequence

from .vocab import Component

if TYPE_CHECKING:
    from .patterns import DayRecord

MIN_ROWS = 15  # days with a symptom score, a food log and some history before the model runs
MIN_DAYS_EATEN = 5  # a component eaten on fewer days is left out (nothing to learn from)
HISTORY = 14  # days in the "own recent median"
NEXT_DAY_WEIGHT = 0.5


@dataclass(frozen=True)
class DoseEffect:
    component: Component
    effect: float  # index points, high-dose day vs low-dose day
    sd: float
    high_dose: float  # this person's high-dose day (80th percentile of their days)
    low_dose: float
    high_days: int  # days at or above ``high_dose`` (with a dose above 0)

    def probability_above(self, threshold: float) -> float:
        return 1 - 0.5 * (1 + math.erf((threshold - self.effect) / (self.sd * math.sqrt(2))))


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gauss-Jordan with partial pivoting (``a`` is symmetric positive definite: ridge-regularised)."""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c and m[r][c]:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit(days: Sequence["DayRecord"], ridge: float = 5.0) -> dict[Component, DoseEffect]:
    """Fit the model on one person's diary. Empty when there is too little data."""
    from .patterns import day_dose  # noqa: PLC0415 (patterns imports this module)

    records = sorted(days, key=lambda r: r.day)
    by_day = {r.day: r for r in records}
    history: list[int] = []
    rows: list[tuple["DayRecord", float]] = []
    for r in records:
        if r.index is None:
            continue
        if len(history) >= 5 and r.has_food_log:
            rows.append((r, r.index - statistics.median(history[-HISTORY:])))
        history.append(r.index)
    if len(rows) < MIN_ROWS:
        return {}
    comps = [c for c in Component if sum(1 for r, _ in rows if day_dose(r, c) > 0) >= MIN_DAYS_EATEN]
    if not comps:
        return {}

    def features(r: "DayRecord") -> list[float]:
        prev = by_day.get(r.day - timedelta(days=1))
        prev_food = prev if prev is not None and prev.has_food_log else None
        x = [day_dose(r, c) for c in comps]
        x += [day_dose(prev_food, c) if prev_food else 0.0 for c in comps]
        x += [float(bool(r.late_night)), float(bool(prev and prev.late_night))]
        x += [float((r.stress or 0) >= 3), float(prev is not None and (prev.stress or 0) >= 3)]
        x.append(float(any((p := by_day.get(r.day - timedelta(days=k))) is not None and p.medication == "missed"
                           for k in (1, 2, 3))))
        x.append(float(bool(r.period_types)))
        return x

    x_raw = [features(r) for r, _ in rows]
    y = [v for _, v in rows]
    n, p = len(x_raw), len(x_raw[0])
    cols = list(zip(*x_raw))
    means = [sum(col) / n for col in cols]
    sds = [max(1e-6, math.sqrt(sum((v - mu) ** 2 for v in col) / n)) for col, mu in zip(cols, means)]
    z = [[(v - mu) / s for v, mu, s in zip(row, means, sds)] for row in x_raw]
    y_mean = sum(y) / n
    yc = [v - y_mean for v in y]

    a = [[sum(z[k][i] * z[k][j] for k in range(n)) + (ridge if i == j else 0.0) for j in range(p)] for i in range(p)]
    b = [sum(z[k][i] * yc[k] for k in range(n)) for i in range(p)]
    beta = _solve(a, b)
    resid = [yc[k] - sum(z[k][i] * beta[i] for i in range(p)) for k in range(n)]
    s2 = sum(e * e for e in resid) / max(1, n - p)

    out: dict[Component, DoseEffect] = {}
    nc = len(comps)
    for i, c in enumerate(comps):
        j = i + nc  # yesterday's dose of the same component
        # Posterior covariance of (b_i, b_j) = s2 * inverse(a)[[i, j]]: two solves, not a full inverse.
        col_i = _solve(a, [1.0 if k == i else 0.0 for k in range(p)])
        col_j = _solve(a, [1.0 if k == j else 0.0 for k in range(p)])
        doses = sorted(day_dose(r, c) for r, _ in rows)
        low, high = doses[int(0.2 * (n - 1))], doses[int(0.8 * (n - 1))]
        if high <= low:
            continue  # high- and low-dose days are the same: nothing to compare yet
        w_today, w_yesterday = (high - low) / sds[i], NEXT_DAY_WEIGHT * (high - low) / sds[j]
        effect = w_today * beta[i] + w_yesterday * beta[j]
        var = s2 * (w_today ** 2 * col_i[i] + w_yesterday ** 2 * col_j[j] + 2 * w_today * w_yesterday * col_i[j])
        out[c] = DoseEffect(c, round(effect, 4), max(1e-6, round(math.sqrt(max(var, 0.0)), 4)), high, low,
                            sum(1 for d in doses if d >= high and d > 0))
    return out
