"""Component levels of a dish we don't have, combined from its ingredients (specs/004-unknown-dishes).

The person confirms the ingredient list; this module turns it into ``DishEvidence`` with plain rules, and the
ordinary verdict engine judges it. No model takes part here.

Rules:
- a component's level is the highest any ingredient gives it (a main ingredient counts at its ``main`` levels,
  a small amount at its ``minor`` levels), and at least what the cooking method implies (deep-fried = high fat);
- two or more separate medium sources of fat add up to high (beef cooked in butter);
- anything the table doesn't know, or an unknown cooking method, leaves the estimate ``incomplete``: the known
  levels are then only a lower bound, so the engine can still warn but never says "Likely OK";
- a mixed dish may hide whole spices, seeds or nuts that nobody listed. With a stricture any amount matters, so
  they stay ``possible`` and the engine keeps its margin for them (verdict.py, ``one_step_up``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from .models import DishEvidence
from .vocab import Component, Level

ESTIMATE_CONFIDENCE = 0.6  # above the engine's "Not sure" line, below any dish we hold a reviewed recipe for
_ADDITIVE = (Component.FAT,)


@dataclass(frozen=True)
class Ingredient:
    id: str
    main: Mapping[Component, Level] = field(default_factory=dict)
    minor: Mapping[Component, Level] = field(default_factory=dict)
    alternatives: tuple[str, ...] = ()

    def levels(self, is_main: bool) -> Mapping[Component, Level]:
        return self.main if is_main else self.minor


@dataclass(frozen=True)
class Preparation:
    id: str
    levels: Mapping[Component, Level] = field(default_factory=dict)
    unknown: bool = False


@dataclass(frozen=True)
class Portion:
    """One confirmed ingredient; ``ingredient`` is None when the table doesn't know it."""

    ingredient: Ingredient | None
    is_main: bool = True


def step_down(level: Level) -> Level:
    return Level(max(Level.NONE, level - 1))


def estimate_dish(dish_id: str, portions: Iterable[Portion], preparation: Preparation | None) -> DishEvidence:
    portions = tuple(portions)
    known = [p for p in portions if p.ingredient is not None]
    sources: dict[Component, list[Level]] = {c: [] for c in Component}
    for p in known:
        for component, level in p.ingredient.levels(p.is_main).items():
            sources[component].append(level)

    components: dict[Component, Level] = {}
    for component, levels in sources.items():
        level = max(levels, default=Level.NONE)
        if component in _ADDITIVE and sum(1 for x in levels if x >= Level.MEDIUM) >= 2:
            level = Level.HIGH
        if preparation is not None:
            level = max(level, preparation.levels.get(component, Level.NONE))
        components[component] = Level(level)

    incomplete = not known or len(known) < len(portions) or preparation is None or preparation.unknown
    alternatives: list[str] = []
    for p in known:
        if p.is_main:
            alternatives += [a for a in p.ingredient.alternatives if a not in alternatives]
    return DishEvidence(
        dish_id=dish_id, components=components, perception_confidence=1.0, resolution_confidence=ESTIMATE_CONFIDENCE,
        alternatives=tuple(alternatives), incomplete=incomplete, estimated=True,
        possible=(Component.SKINS_SEEDS_NUTS,) if len(portions) > 1 else (),
    )
