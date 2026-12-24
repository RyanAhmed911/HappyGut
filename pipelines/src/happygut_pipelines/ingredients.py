"""The ingredient table (data/seeds/ingredients/ingredients.yaml) and what it is used for.

- ``IngredientTable.find``: the table's ingredient for a free-text name ("grilled ribeye steak" → beef);
- ``IngredientTable.portion`` / ``preparation``: what the engine needs to estimate a dish we don't have;
- ``same_dish``: whether a name that *looks* like a dish's name really means that dish. Trigram similarity alone
  matched "chickpea curry" to chicken curry; here a food word only ever matches the same food.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from happygut_engine import Component, Ingredient, Level, Preparation, step_down

from .seeds import DEFAULT_SEEDS, DishSeed, _read

FILE = Path("ingredients") / "ingredients.yaml"
KINDS = {"meat", "poultry", "fish", "egg", "pulse", "grain", "vegetable", "allium", "fruit", "nut", "dairy", "fat",
         "spice", "seasoning", "sweet", "drink"}
PROTEINS = {"meat", "poultry", "fish", "egg", "pulse"}
_WORD = re.compile(r"[^\W_]+(?:[\u0981-\u0983\u09bc-\u09d7\u200c\u200d][^\W_]*)*", re.UNICODE)
WORD_MATCH = 0.7  # how alike two words must be (0-1) to count as spellings of one word
JOINED_MATCH = 0.85  # the same for whole names with the spaces taken out ("cheeseburger", "cheese burger")


def words(text: str) -> list[str]:
    return _WORD.findall(unicodedata.normalize("NFC", text).lower())


@lru_cache(maxsize=50_000)
def alike(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


@dataclass(frozen=True)
class IngredientInfo:
    id: str
    name_en: str
    name_bn: str
    kind: str
    usual_main: bool
    aliases: tuple[str, ...]
    ingredient: Ingredient

    def usual_levels(self) -> dict[Component, Level]:
        return dict(self.ingredient.levels(self.usual_main))


@dataclass(frozen=True)
class PreparationInfo:
    id: str
    name_en: str
    name_bn: str
    preparation: Preparation


@dataclass
class IngredientTable:
    ingredients: dict[str, IngredientInfo] = field(default_factory=dict)
    preparations: dict[str, PreparationInfo] = field(default_factory=dict)
    status: str = "approved"
    dish_words: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        self._names: dict[tuple[str, ...], str] = {}
        for info in self.ingredients.values():
            for name in (info.name_en, info.name_bn, *info.aliases):
                if key := tuple(words(name)):
                    self._names.setdefault(key, info.id)
        self._longest = max((len(k) for k in self._names), default=0)
        self._single = {k[0]: i for k, i in self._names.items() if len(k) == 1}

    @classmethod
    def from_seeds(cls, seeds: Path = DEFAULT_SEEDS, include_drafts: bool = False) -> "IngredientTable":
        path = seeds / FILE
        if not path.exists():
            return cls()
        raw = _read(path)
        if raw.get("status") != "approved" and not include_drafts:
            return cls()
        alternatives = raw.get("alternatives") or {}
        ingredients = {r["id"]: _ingredient(r, tuple(alternatives.get(r["kind"], ()))) for r in raw["ingredients"]}
        preparations = {r["id"]: PreparationInfo(r["id"], r["en"], r["bn"], Preparation(
            r["id"], _levels(r.get("levels")), bool(r.get("unknown", False)))) for r in raw["preparations"]}
        dish_words = frozenset(w for x in raw.get("dish_words") or () for w in words(str(x)))
        return cls(ingredients, preparations, raw.get("status", "draft"), dish_words)

    # ------------------------------------------------------------ lookup

    def mentioned(self, tokens: list[str]) -> list[tuple[str, range]]:
        """Ingredients named in ``tokens``, longest name first at each place, with the words they cover."""
        out, i = [], 0
        while i < len(tokens):
            for n in range(min(self._longest, len(tokens) - i), 0, -1):
                hit = self._get(tuple(tokens[i:i + n]))
                if hit:
                    out.append((hit, range(i, i + n)))
                    i += n
                    break
            else:
                i += 1
        return out

    def _get(self, key: tuple[str, ...]) -> str | None:
        if key in self._names:
            return self._names[key]
        last = key[-1]
        if last.isascii() and len(last) > 3 and last.endswith("s"):  # a plural the table doesn't list
            return self._names.get((*key[:-1], last[:-1]))
        return None

    def find(self, name: str) -> IngredientInfo | None:
        """The ingredient a name means: the last one it mentions ("chicken sausage" is its own entry, "grilled
        chicken" is chicken, "coconut milk rice" is rice), or a close spelling of a one-word name."""
        tokens = words(name)
        hits = self.mentioned(tokens)
        if hits:
            return self.ingredients[hits[-1][0]]
        if len(tokens) == 1 and len(tokens[0]) >= 5:
            best = max(self._single, key=lambda w: alike(tokens[0], w), default=None)
            if best and len(best) >= 5 and alike(tokens[0], best) >= 0.85:
                return self.ingredients[self._single[best]]
        return None

    def food_word(self, word: str) -> str | None:
        return self._get((word,))

    # ------------------------------------------------------------ does this name mean this dish?

    def of_dish(self, dish: DishSeed) -> set[str]:
        """Ids of the ingredients a dish is known to have, from its recipe and its names."""
        found: set[str] = set()
        for text in (dish.name_en, dish.name_bn, *dish.aliases, *(i.get("name", "") for i in dish.raw.get("ingredients") or [])):
            found.update(i for i, _ in self.mentioned(words(text)))
        return found

    def same_dish(self, query: str, name: str, dish: DishSeed, dish_ingredients: set[str]) -> bool:
        """True when ``query`` is a way of writing ``name``, one of ``dish``'s names, possibly inside a longer phrase.

        Every word of the dish's name must be in the query (spelling variants count, another food doesn't), and
        what the query says beyond the name must not make it a different dish ("beans on toast" isn't toast)."""
        if not self.ingredients:
            return True
        q, n = words(query), words(name)
        if not q or not n:
            return False
        if q == n:
            return True
        used: set[int] = set()
        if alike("".join(q), "".join(n)) >= JOINED_MATCH and not self._swapped(q, n):
            used = set(range(len(q)))
        else:
            for w in n:
                score, i = max(((self._word_score(x, w), i) for i, x in enumerate(q) if i not in used), default=(0.0, -1))
                if score < WORD_MATCH:
                    return False
                used.add(i)
        return not self._adds(q, used, dish, dish_ingredients)

    def _word_score(self, query_word: str, name_word: str) -> float:
        if query_word == name_word:
            return 1.0
        a, b = self.food_word(query_word), self.food_word(name_word)
        if a and b:
            return 1.0 if a == b else 0.0
        score = alike(query_word, name_word)
        if a:  # a food spelled correctly is not a misspelling of something else
            return score if score >= JOINED_MATCH else 0.0
        if score < 1.0 and any(alike(query_word, w) > score and i != b for w, i in self._single.items()
                               if abs(len(w) - len(query_word)) <= 2):
            return 0.0  # closer to another food ("chikpea" is chickpea, not chicken)
        return score

    def _swapped(self, q: list[str], n: list[str]) -> bool:
        """Two names that read alike but name different foods."""
        a, b = {self.food_word(w) for w in q} - {None}, {self.food_word(w) for w in n} - {None}
        return bool(a - b) and bool(b - a)

    def _adds(self, q: list[str], used: set[int], dish: DishSeed, has: set[str]) -> bool:
        own = {w for name in (dish.name_en, dish.name_bn, *dish.aliases) for w in words(name)}
        if any(i not in used and w in self.dish_words and w not in own for i, w in enumerate(q)):
            return True  # another kind of dish
        kinds = {self.ingredients[i].kind for i in has} & (PROTEINS - {"egg"})
        for ingredient_id, span in self.mentioned(q):
            if set(span) <= used or ingredient_id in has:
                continue
            info = self.ingredients[ingredient_id]
            if info.kind in PROTEINS and kinds and info.kind not in kinds:
                return True  # built on another kind of meat, fish or pulse
            for component, level in info.usual_levels().items():
                known = dish.components.get(component) or Level.NONE
                strict = component == Component.SKINS_SEEDS_NUTS  # any amount matters with a stricture
                if level > known and (level >= Level.MEDIUM or strict):
                    return True
        return False


def _levels(raw: dict | None) -> dict[Component, Level]:
    out = {}
    for key, value in (raw or {}).items():
        level = Level.parse(value)
        if level:
            out[Component(key)] = level
    return out


def _ingredient(raw: dict, alternatives: tuple[str, ...]) -> IngredientInfo:
    main = _levels(raw["main"])
    minor = _levels(raw["minor"]) if "minor" in raw else {c: step_down(v) for c, v in main.items() if step_down(v)}
    return IngredientInfo(
        id=raw["id"], name_en=raw["en"], name_bn=raw["bn"], kind=raw["kind"], usual_main=raw.get("usual", "main") == "main",
        aliases=tuple(str(a) for a in raw.get("aliases") or ()),
        ingredient=Ingredient(raw["id"], main, minor, alternatives),
    )


def validate(seeds: Path = DEFAULT_SEEDS, dish_ids: set[str] | None = None) -> list[str]:
    """Problems in the ingredient table; empty means it is consistent."""
    path = seeds / FILE
    if not path.exists():
        return []
    raw = _read(path)
    errors: list[str] = []
    vocab = {c.value for c in Component}
    if raw.get("status") == "approved" and not (raw.get("reviewed_by") and raw.get("sources")):
        errors.append("ingredients: an approved table needs reviewed_by and sources")
    for kind, dishes in (raw.get("alternatives") or {}).items():
        if kind not in KINDS:
            errors.append(f"ingredients: alternatives for unknown kind {kind}")
        errors += [f"ingredients: alternative {d} does not exist" for d in dishes if dish_ids is not None and d not in dish_ids]
    owner: dict[tuple[str, ...], str] = {}
    seen: set[str] = set()
    for r in [*(raw.get("ingredients") or []), *(raw.get("preparations") or [])]:
        rid = r.get("id")
        if not rid or rid in seen:
            errors.append(f"ingredients: missing or duplicate id {rid}")
        seen.add(rid)
        if not r.get("en") or not r.get("bn"):
            errors.append(f"ingredient {rid}: needs an English and a Bangla name")
        for part in ("main", "minor", "levels"):
            for key, value in (r.get(part) or {}).items():
                if key not in vocab or value not in {"low", "medium", "high"}:
                    errors.append(f"ingredient {rid}: {part} has {key}: {value}")
    for r in raw.get("ingredients") or []:
        if r.get("kind") not in KINDS:
            errors.append(f"ingredient {r.get('id')}: unknown kind {r.get('kind')}")
        if "main" not in r:
            errors.append(f"ingredient {r.get('id')}: needs main levels")
            continue
        main, minor = _levels(r["main"]), _levels(r.get("minor"))
        errors += [f"ingredient {r['id']}: a small amount has more {c.value} than a main part" for c, v in minor.items()
                   if v > main.get(c, Level.NONE)]
        for name in {tuple(words(str(x))) for x in (r["en"], r["bn"], *(r.get("aliases") or []))}:
            if owner.setdefault(name, r["id"]) != r["id"]:
                errors.append(f"ingredient name {' '.join(name)!r} used by both {owner[name]} and {r['id']}")
    return errors
