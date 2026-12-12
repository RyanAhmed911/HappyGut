"""Grams of FODMAPs per serving for the demo dishes, and where the dish files' levels disagree.

Reads ``data/seeds/composition/recipe_amounts.yaml`` (ingredient amounts per serving, nearest standard recipe)
and ``fodmap_reference.yaml`` (FODMAP content per 100 g with sources and the 0.3 g per serving cut-off),
estimates fructans, GOS and lactose per serving, and compares them with the levels in
``data/seeds/dishes/*.yaml``. Nothing is changed in the dish files: disagreements are listed in
``data/review/composition_check.md`` for review (docs/seed-review.md).

    cd pipelines
    uv run python -m happygut_pipelines.composition   # also writes apps/web/src/data/portion_units.json
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SEEDS = ROOT / "data" / "seeds"
LOW = ("none", "low")
HIGH = ("medium", "high")


def _read(path: Path) -> dict | list:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@dataclass
class Estimate:
    dish: str
    serving: str
    match: str
    note: str = ""
    fructans: float = 0.0
    gos: tuple[float, float] = (0.0, 0.0)
    lactose: float = 0.0
    lactose_upper: float = 0.0  # from yoghurt total sugars: an upper bound
    unmeasured: list[str] = field(default_factory=list)  # onion/garlic given in spoons: fructans are a lower bound
    contributors: list[str] = field(default_factory=list)


def reference_food(ingredient: str, foods: dict) -> str | None:
    """The reference food for an ingredient name, most specific match first ("Spring onion" and "Coconut milk"
    have no reference value and match nothing)."""
    name = ingredient.lower()
    if "spring onion" in name or "coconut" in name:
        return None
    for key in ("shallot", "garlic", "onion", "chickpea", "lentil", "wheat_flour", "milk", "yogurt", "rice_cooked"):
        if any(m in name for m in foods[key].get("matches", [])):
            return key
    return None


def estimate(row: dict, foods: dict) -> Estimate:
    e = Estimate(row["dish"], row["serving"], row["match"], row.get("note") or "")
    lo = hi = 0.0
    for item in row["per_serving"]:
        food = reference_food(item["ingredient"], foods)
        if food is None:
            if "spring onion" in item["ingredient"].lower():  # has fructans, but we have no sourced value for it
                e.unmeasured.append(f"{item['ingredient']} ({item.get('g', item.get('amount', '?'))} g, no reference value)")
            continue
        grams = item.get("g", item.get("ml"))
        ref = foods[food]
        if grams is None:
            if "fructans_g_per_100g" in ref and ref["fructans_g_per_100g"] > 0:
                e.unmeasured.append(f"{item['ingredient']} ({item.get('amount', '?')})")
            continue
        if "fructans_g_per_100g" in ref:
            g = grams * ref["fructans_g_per_100g"] / 100
            e.fructans += g
            if g >= 0.05:
                e.contributors.append(f"{item['ingredient']} {grams:g} g → {g:.2f} g fructans")
        if "gos_g_per_100g" in ref:
            a, b = ref["gos_g_per_100g"]
            lo += grams * a / 100
            hi += grams * b / 100
            e.contributors.append(f"{item['ingredient']} {grams:g} g → {grams * a / 100:.2f}-{grams * b / 100:.2f} g GOS")
        if "lactose_g_per_100g" in ref:
            e.lactose += grams * ref["lactose_g_per_100g"] / 100
        if "lactose_g_per_100g_upper" in ref:
            e.lactose_upper += grams * ref["lactose_g_per_100g_upper"] / 100
    e.gos = (round(lo, 2), round(hi, 2))
    e.fructans = round(e.fructans, 2)
    e.lactose = round(e.lactose, 2)
    e.lactose_upper = round(e.lactose_upper, 2)
    return e


def flags(e: Estimate, levels: dict, cutoff: float) -> list[str]:
    """Where the dish file's level and the estimate disagree, read against the 0.3 g per serving cut-off."""
    out = []
    fr = levels.get("fructans")
    if e.fructans >= cutoff and fr in LOW:
        out.append(f"fructans listed {fr}, estimate {e.fructans:.2f} g is above the {cutoff} g cut-off")
    if fr == "none" and e.fructans < cutoff and (e.fructans >= 0.05 or e.unmeasured):
        out.append(f"fructans listed none, but the recipe has onion or garlic ({e.fructans:.2f} g or more)")
    if e.fructans < cutoff and not e.unmeasured and fr in HIGH:
        out.append(f"fructans listed {fr}, estimate {e.fructans:.2f} g is below the cut-off (the local recipe may add onion or garlic)")
    go = levels.get("gos")
    if e.gos[0] >= cutoff and go in LOW:
        out.append(f"GOS listed {go}, estimate {e.gos[0]:.2f}-{e.gos[1]:.2f} g is above the cut-off even at the low end")
    if 0 < e.gos[1] < cutoff and go in HIGH:
        out.append(f"GOS listed {go}, estimate {e.gos[0]:.2f}-{e.gos[1]:.2f} g is below the cut-off")
    lac = levels.get("lactose")
    if max(e.lactose, e.lactose_upper) >= 1.0 and lac == "none":
        out.append(f"lactose listed none, but the recipe has milk or curd ({max(e.lactose, e.lactose_upper):.1f} g)")
    return out


def run(seeds: Path = SEEDS) -> tuple[list[Estimate], dict[str, list[str]], dict]:
    ref = _read(seeds / "composition" / "fodmap_reference.yaml")
    rows = _read(seeds / "composition" / "recipe_amounts.yaml")
    cutoff = ref["cutoffs"]["fructans_g_per_serving"]
    estimates, found = [], {}
    for row in rows:
        e = estimate(row, ref["foods"])
        dish = _read(seeds / "dishes" / f"{row['dish'].split('.', 1)[1]}.yaml")
        found[e.dish] = flags(e, dish.get("components") or {}, cutoff)
        estimates.append(e)
    levels = {e.dish: (_read(seeds / "dishes" / f"{e.dish.split('.', 1)[1]}.yaml").get("components") or {})
              for e in estimates}
    return estimates, found, {"cutoff": cutoff, "levels": levels}


def markdown(estimates: list[Estimate], found: dict[str, list[str]], meta: dict) -> str:
    lv = meta["levels"]
    lines = [
        "# Composition check: FODMAP grams per serving against the dish files",
        "",
        f"*Generated {date.today().isoformat()} by `pipelines/src/happygut_pipelines/composition.py` from "
        "`data/seeds/composition/` (recipe amounts from the nearest Indian standard recipe; FODMAP values per 100 g "
        "from the sources in `fodmap_reference.yaml`). Estimates, not measurements: cooking, soaking, variety and the "
        "real Bangladeshi recipe all change them. Nothing in the dish files was changed.*",
        "",
        f"Cut-off: {meta['cutoff']} g of fructans per serving (Varney et al. 2017, as quoted in Molecules 2024, "
        "DOI 10.3390/molecules29020282). GOS ranges are for dry lentils and chickpeas before soaking and cooking.",
        "",
        "| Dish | Serving | Match | Fructans g (level) | GOS g (level) | Lactose g (level) |",
        "|---|---|---|---|---|---|",
    ]
    for e in estimates:
        c = lv[e.dish]
        fr = f"{e.fructans:.2f}{'+' if e.unmeasured else ''} ({c.get('fructans')})"
        go = f"{e.gos[0]:.2f}-{e.gos[1]:.2f} ({c.get('gos')})" if e.gos[1] else f"– ({c.get('gos')})"
        la = (f"{e.lactose:.1f}" if e.lactose else "") + (f" ≤{e.lactose_upper:.1f}" if e.lactose_upper else "")
        lines.append(f"| {e.dish} | {e.serving} | {e.match} | {fr} | {go} | {(la.strip() or '–')} ({c.get('lactose')}) |")
    lines += ["", "\"+\" means onion or garlic is given in spoons in the source, so the fructan figure is a lower bound.", "",
              "## For review: the level in the dish file and the estimate disagree", ""]
    n = 0
    for e in estimates:
        for f in found[e.dish]:
            n += 1
            lines.append(f"- **{e.dish}** ({e.match} match): {f}.")
    if not n:
        lines.append("None.")
    lines += ["", "## Where the estimates come from", ""]
    for e in estimates:
        if e.contributors or e.unmeasured:
            extra = f"; in spoons (not counted): {', '.join(e.unmeasured)}" if e.unmeasured else ""
            lines.append(f"- {e.dish}: {'; '.join(e.contributors) or '–'}{extra}")
    lines += ["", "## How each recipe differs from the dish", ""]
    lines += [f"- {e.dish} ({e.match}): {e.note}" for e in estimates if e.note]
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    estimates, found, meta = run()
    out = ROOT / "data" / "review" / "composition_check.md"
    out.write_text(markdown(estimates, found, meta), encoding="utf-8")
    print(f"{len(estimates)} dishes, {sum(len(v) for v in found.values())} disagreements → {out.relative_to(ROOT)}")
    print(f"portion units → {write_web_units().relative_to(ROOT)}")



# ---------------------------------------------------------------- local portion units for the diary

WEB_UNITS = ROOT / "apps" / "web" / "src" / "data" / "portion_units.json"


def portion_units(seeds: Path = SEEDS) -> dict[str, dict[str, str]]:
    """dish id -> the local unit that "Normal" stands for, in English and Bangla (from portions.yaml)."""
    out: dict[str, dict[str, str]] = {}
    for unit in _read(seeds / "composition" / "portions.yaml")["units"]:
        for dish in unit["dishes"]:
            if not (seeds / "dishes" / f"{dish}.yaml").exists():
                raise ValueError(f"portions.yaml names an unknown dish: {dish}")
            out[f"dish.{dish}"] = {"en": unit["unit_en"], "bn": unit["unit_bn"]}
    return dict(sorted(out.items()))


def write_web_units(seeds: Path = SEEDS, path: Path = WEB_UNITS) -> Path:
    import json  # noqa: PLC0415

    path.write_text(json.dumps(portion_units(seeds), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    main()
