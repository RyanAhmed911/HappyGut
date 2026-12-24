"""Dishes we have no recipe for: a proposed ingredient list, the person's confirmation, and the engine's estimate.

1. A model proposes what the dish is usually made of (``RoutedBreakdown``). Nothing is judged on that.
2. The person confirms or corrects the list in the app.
3. The engine combines the confirmed ingredients' reviewed levels (``happygut_engine.estimate``) and judges the
   dish with the same rules as any other. Without a model, step 1 is empty and the person picks the ingredients.

An estimate travels with its dish in the meal check's ``dishes`` JSON, so it needs no table of its own.
"""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models import Model

from happygut_engine import DishEvidence, Portion, estimate_dish
from happygut_pipelines.ingredients import IngredientTable

from . import router
from .prompts import Prompt
from .router import Router

MAX_INGREDIENTS = 15
PROPOSAL_TIMEOUT_S = 10.0  # over all models: after this the person picks the ingredients instead of waiting
PreparationId = Literal["raw", "boiled", "stewed", "grilled", "baked", "curry", "pan_fried", "deep_fried", "other"]


# ---------------------------------------------------------------- what the model proposes
# No length limits in these three: Gemini rejects nested limits as "too many states". ``proposal`` applies them.

class ProposedIngredient(BaseModel):
    name: str
    amount: Literal["main", "small"] = "main"


class DishBreakdown(BaseModel):
    number: int
    known: bool = True
    ingredients: list[ProposedIngredient] = Field(default_factory=list)
    preparation: PreparationId = "other"


class Breakdown(BaseModel):
    dishes: list[DishBreakdown] = Field(default_factory=list)


# ---------------------------------------------------------------- what the person confirms

class ConfirmedIngredient(BaseModel):
    id: str | None = Field(default=None, max_length=40)  # None = something that isn't in our table
    name: str = Field(default="", max_length=60)  # only kept for an ingredient we don't know
    main: bool = True


class ConfirmedDish(BaseModel):
    index: int = Field(ge=0, le=11)
    ingredients: list[ConfirmedIngredient] = Field(min_length=1, max_length=MAX_INGREDIENTS)
    preparation: PreparationId


class Confirmation(BaseModel):
    dishes: list[ConfirmedDish] = Field(min_length=1, max_length=12)
    lang: Literal["bn", "en"] | None = None


# ---------------------------------------------------------------- the model step

class Breaker(Protocol):
    async def breakdown(self, dishes: list[str]) -> "tuple[Breakdown, str, str, dict | None]": ...


class RoutedBreakdown:
    """Asks for the usual ingredients of dishes we don't know, on the router's own task."""

    def __init__(self, router_: Router, prompt: Prompt, table: IngredientTable, timeout_s: float = 12.0):
        self.router, self.prompt, self.timeout_s = router_, prompt, timeout_s
        self.names = "; ".join(i.name_en for i in table.ingredients.values())
        self.agent = Agent(output_type=Breakdown, retries=1)

    async def breakdown(self, dishes: list[str]) -> tuple[Breakdown, str, str, dict | None]:
        listed = "\n".join(f"{i}. {name}" for i, name in enumerate(dishes, start=1))
        instructions, message = self.prompt.parts(ingredient_names=self.names, dishes=listed)

        async def call(model: Model) -> Breakdown:
            result = await self.agent.run(
                message or listed, model=model, instructions=instructions,
                model_settings={"temperature": self.prompt.temperature, "timeout": self.timeout_s},
                timeout=self.timeout_s * 1.5)
            router.note_usage(result)
            return result.output

        routed = await self.router.run(router.INGREDIENTS, call)
        return routed.output, routed.model, self.prompt.ref, routed.trace()


# ---------------------------------------------------------------- the estimate stored with a dish

def proposal(table: IngredientTable, item: DishBreakdown | None) -> dict:
    """The unconfirmed estimate shown to the person. Names are matched to the table; the same one twice is merged."""
    rows: dict[str, dict] = {}
    for x in (item.ingredients if item and item.known else []):
        name = " ".join(x.name.split())[:60]
        if not name:
            continue
        info = table.find(name)
        row = rows.setdefault(info.id if info else name.lower(),
                              {"id": info.id if info else None, "name": info.name_en if info else name, "main": False})
        row["main"] = row["main"] or x.amount == "main"
    return {"confirmed": False, "ingredients": list(rows.values())[:MAX_INGREDIENTS],
            "preparation": item.preparation if item and rows else "other"}


def confirmed(table: IngredientTable, dish: ConfirmedDish, scrub) -> dict:
    """The estimate as the person confirmed it. A made-up id counts as unknown; free text is scrubbed of details."""
    rows: dict[str, dict] = {}
    for x in dish.ingredients:
        info = table.ingredients.get(x.id or "")
        name = info.name_en if info else scrub(x.name.strip())
        row = rows.setdefault(info.id if info else name.lower(), {"id": info.id if info else None, "name": name, "main": False})
        row["main"] = row["main"] or x.main
    return {"confirmed": True, "ingredients": list(rows.values()), "preparation": dish.preparation}


def evidence(table: IngredientTable, estimate: dict, index: int) -> DishEvidence:
    portions = []
    for row in estimate["ingredients"]:
        info = table.ingredients.get(row["id"] or "")
        portions.append(Portion(info.ingredient if info else None, bool(row["main"])))
    prep = table.preparations.get(estimate["preparation"])
    return estimate_dish(f"estimate:{index}", portions, prep.preparation if prep else None)


def ingredient_names(table: IngredientTable, estimate: dict, lang: str) -> list[str]:
    out = []
    for row in estimate["ingredients"]:
        info = table.ingredients.get(row["id"] or "")
        if info or row["name"]:
            out.append((info.name_bn if lang == "bn" else info.name_en) if info else row["name"])
    return out


def catalogue(table: IngredientTable) -> dict:
    """Everything the app needs to show and edit an ingredient list, in both languages."""
    return {
        "ingredients": [{"id": i.id, "name_en": i.name_en, "name_bn": i.name_bn, "kind": i.kind, "main": i.usual_main,
                         "aliases": list(i.aliases)} for i in table.ingredients.values()],
        "preparations": [{"id": p.id, "name_en": p.name_en, "name_bn": p.name_bn} for p in table.preparations.values()],
    }
