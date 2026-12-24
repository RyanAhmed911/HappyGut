"""Knowledge layer seen by the meal check: dish resolution, components, Rule Cards, alternatives.

The in-memory implementation loads approved seeds (the same MemoryGraph the foodgraph MCP
uses offline). A Neo4j adapter can implement the same protocol later (spec 002 T019).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from happygut_engine import DishEvidence, RuleCard
from happygut_pipelines.graph import MemoryGraph, RuleRef, name_score, normalise_name
from happygut_pipelines.ingredients import IngredientTable

MIN_RESOLUTION_SCORE = 0.45


@dataclass(frozen=True)
class Resolution:
    dish_id: str
    name_en: str
    name_bn: str
    matched_name: str
    score: float


class Knowledge(Protocol):
    reviewed_only: bool

    def resolve(self, *names: str) -> Resolution | None: ...
    def evidence(self, dish_id: str, perception_confidence: float, resolution_confidence: float) -> DishEvidence: ...
    def names(self, dish_id: str) -> tuple[str, str]: ...
    def rules(self) -> list[RuleCard]: ...
    def rule_ref(self, rule_id: str) -> RuleRef: ...
    def alternatives_pool(self) -> dict[str, DishEvidence]: ...
    def counts(self) -> dict[str, int]: ...
    def all_names(self) -> list[str]: ...


class MemoryKnowledge:
    def __init__(self, graph: MemoryGraph, reviewed_only: bool, ingredients: IngredientTable | None = None):
        self.graph = graph
        self.ingredients = ingredients or IngredientTable()
        self._dish_ingredients = {d.id: self.ingredients.of_dish(d) for d in graph.dishes.values()}
        self.reviewed_only = reviewed_only
        self._refs = {r.ref.id: r.ref for r in graph.rules}
        self._pool = {d.id: d.to_evidence() for d in graph.dishes.values()}
        # Every name and alias, normalised, for the exact-name path that lets a typed meal skip the model.
        # A name shared by two dishes is ambiguous and is left to the model.
        owners: dict[str, set[str]] = {}
        for d in graph.dishes.values():
            for n in (d.name_en, d.name_bn, *d.aliases):
                if n and n.strip():
                    owners.setdefault(normalise_name(n.strip(" .!?")), set()).add(d.id)
        self._exact = {n: next(iter(ids)) for n, ids in owners.items() if len(ids) == 1}

    @classmethod
    def from_seeds(cls, seeds_dir: Path, include_drafts: bool = False) -> "MemoryKnowledge":
        graph = MemoryGraph.from_seeds(seeds_dir, include_drafts=include_drafts)
        # "Reviewed only" describes what was actually loaded, not the flag: no draft dish and no draft Rule Card.
        drafts = any(d.status != "approved" for d in graph.dishes.values()) or any(r.ref.status != "approved" for r in graph.rules)
        table = IngredientTable.from_seeds(seeds_dir, include_drafts=include_drafts)
        return cls(graph, reviewed_only=not drafts and table.status == "approved", ingredients=table)

    def resolve(self, *names: str) -> Resolution | None:
        """The dish these names (English, Bangla) mean, or None. A look-alike name isn't enough: it must also name
        the same food (``IngredientTable.same_dish``), so an unknown dish stays unknown instead of becoming another."""
        candidates = []
        for query in names:
            if not query or not query.strip():
                continue
            for dish in self.graph.dishes.values():
                for name in (dish.name_en, dish.name_bn, *dish.aliases):
                    score = round(name_score(name, query), 3)
                    if score >= MIN_RESOLUTION_SCORE:
                        candidates.append((-score, -len(normalise_name(name)), dish.id, name, query))
        # Best score first; equal scores: the longer name is the more specific dish (as in MemoryGraph.search_dish).
        for score, _, dish_id, name, query in sorted(candidates):
            d = self.graph.dishes[dish_id]
            if self.ingredients.same_dish(query, name, d, self._dish_ingredients[dish_id]):
                return Resolution(d.id, d.name_en, d.name_bn, name, -score)
        return None

    def exact(self, name: str) -> Resolution | None:
        """The dish whose name or alias is exactly ``name`` (case, spacing and end punctuation ignored), else None."""
        dish_id = self._exact.get(normalise_name(name.strip(" .!?")))
        if dish_id is None:
            return None
        d = self.graph.dishes[dish_id]
        return Resolution(d.id, d.name_en, d.name_bn, name, 1.0)

    def evidence(self, dish_id: str, perception_confidence: float, resolution_confidence: float) -> DishEvidence:
        return self.graph.dishes[dish_id].to_evidence(perception_confidence, resolution_confidence)

    def names(self, dish_id: str) -> tuple[str, str]:
        d = self.graph.dishes[dish_id]
        return d.name_en, d.name_bn

    def rules(self) -> list[RuleCard]:
        return self.graph.engine_rules()

    def rule_ref(self, rule_id: str) -> RuleRef:
        return self._refs[rule_id]

    def alternatives_pool(self) -> dict[str, DishEvidence]:
        return self._pool

    def counts(self) -> dict[str, int]:
        return {"dishes": len(self.graph.dishes), "rule_cards": len(self.graph.rules)}

    def all_names(self) -> list[str]:
        """Every dish name and alias (used to stop the PII models from scrubbing dish names)."""
        return [n for d in self.graph.dishes.values() for n in (d.name_en, d.name_bn, *d.aliases)]
