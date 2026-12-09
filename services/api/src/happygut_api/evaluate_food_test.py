"""How well the 3-day food test works, on simulated patients (roadmap F7; evals/RESULTS.md section 1d).

For each of the realistic ("hard mode") simulated patients of ``evaluate``: run the Pattern Finder the
app uses (v0.2) on their 120-day diary; for every food it calls "likely" or "possible", build the test
plan from their own logged dishes, simulate the six test days with their hidden truth, and score it.
The truth says whether each tested food really raises their symptoms, so we can count how often the
test confirms a real trigger and how often it clears a false one.

Everything here is simulated. Run: ``uv run python -m happygut_api.evaluate_food_test``
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date

from happygut_engine import Component, find_patterns, hbi
from happygut_engine.food_test import (
    INCOMPLETE,
    LINKED,
    NOT_LINKED,
    UNCLEAR,
    Dish,
    make_plan,
    noise_sd,
    score,
    simulate_test,
)
from happygut_engine.patterns import LIKELY, PATTERNS_V02, POSSIBLE
from happygut_engine.simulate import MenuItem, simulate

from .demo import build_menu
from .evaluate import ROOT, SEEDS, dose_quantiles, food_candidates, hard_config, patient_config, records
from .knowledge import MemoryKnowledge

OUTCOMES = (LINKED, UNCLEAR, NOT_LINKED, INCOMPLETE)
FIRST_UNTUNED = 200  # patients 0-199 were used to choose the cut-offs in food_test.py


def own_dishes(sim, by_name: dict[str, MenuItem]) -> list[Dish]:
    """The dishes in a person's diary, with when and how often they logged them."""
    seen: dict[str, list] = {}
    for day in sim:
        if not day.logged:
            continue
        for f in day.foods:
            row = seen.setdefault(f.name, [set(), 0])
            row[0].add(f.time_of_day)
            row[1] += 1
    return [Dish(name, frozenset(meals), by_name[name].components, n) for name, (meals, n) in seen.items()]


def test_patient(args: tuple) -> list[dict]:
    i, menu, candidates, quantiles = args
    config, truth = patient_config(i, candidates)
    config, truth = hard_config(i, config, truth, menu, quantiles)

    sim = simulate(config, menu)
    by_name = {m.name: m for m in menu}
    days = records(sim, by_name, config)
    results = find_patterns(days, config=PATTERNS_V02)
    flagged = [r for r in results if r.group == "food" and r.label in (LIKELY, POSSIBLE)]
    hold = [Component(r.factor.split(":", 1)[1]) for r in flagged]
    dishes = own_dishes(sim, by_name)
    spread = noise_sd(days)
    out = []
    for r in flagged:
        comp = Component(r.factor.split(":", 1)[1])
        plan = make_plan(days, dishes, comp, r.basis or "day_total", hold)
        row = {"patient": i, "factor": r.factor, "label": r.label, "true": r.factor in truth, "noise": spread}
        if plan is None:
            out.append({**row, "outcome": "no_plan"})
            continue
        test = simulate_test(config, menu, plan)
        indices = {n + 1: hbi(d.items).score for n, d in enumerate(test)}
        res = score(plan, indices, spread)
        out.append({**row, "outcome": res.outcome, "difference": res.difference, "probability": res.probability})
    return out


def run(patients: int, workers: int, first: int = 0) -> dict:
    knowledge = MemoryKnowledge.from_seeds(SEEDS)
    menu = build_menu(knowledge)
    candidates = food_candidates(menu)
    quantiles = dose_quantiles(menu)
    jobs = [(i, menu, candidates, quantiles) for i in range(first, first + patients)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = [row for batch in pool.map(test_patient, jobs, chunksize=4) for row in batch]
    table = {}
    for truth in (True, False):
        for label in (LIKELY, POSSIBLE, "any"):
            sel = [r for r in rows if r["true"] is truth and (label == "any" or r["label"] == label)]
            counts = Counter(r["outcome"] for r in sel)
            table[f"{'true' if truth else 'false'}_{label}"] = {"tested": len(sel), **{o: counts.get(o, 0) for o in (*OUTCOMES, "no_plan")}}
    return {"date": date.today().isoformat(), "patients": patients, "first_patient": first, "simulated_cohort": True,
            "pattern_version": PATTERNS_V02.version, "table": table, "rows": rows}


def markdown(s: dict) -> str:
    def line(key: str, name: str) -> str:
        t = s["table"][key]
        n = t["tested"] - t["no_plan"]
        pct = lambda k: f"{t[k]} ({round(100 * t[k] / n)}%)" if n else "–"  # noqa: E731
        return f"| {name} | {n} | {pct(LINKED)} | {pct(UNCLEAR)} | {pct(NOT_LINKED)} | {t['no_plan']} |"

    return "\n".join([
        "## 1d. The 3-day food test, on simulated patients",
        "",
        f"*{s['patients']} simulated patients with realistic diaries (hard mode; patients {s['first_patient']}-"
        f"{s['first_patient'] + s['patients'] - 1}, not the ones the test's cut-offs were chosen on), Pattern Finder "
        f"{s['pattern_version']}, run {s['date']}. Simulated data only.*",
        "",
        "For every food the Pattern Finder calls likely or possible after 120 days, the app's test plan is built "
        "from the patient's own logged dishes (3 days with more of it, then 3 without, other suspected foods kept "
        "low), the six days are simulated with the patient's hidden truth, and the test is scored "
        "(`happygut_engine.food_test`).",
        "",
        "| Food flagged by the diary | Tests | Linked | Unclear: repeat | Not linked | No plan possible |",
        "|---|---|---|---|---|---|",
        line("true_any", "Really a trigger"),
        line("false_any", "Not a trigger (a false link from the diary)"),
        line("true_likely_contributor", "Flagged likely, really a trigger"),
        line("false_likely_contributor", "Flagged likely, not a trigger"),
        "",
        "Reproduce: `cd services/api; uv run python -m happygut_api.evaluate_food_test`.",
        "",
    ])


def for_web(s: dict) -> dict:
    """The numbers the food test screen quotes."""
    pick = lambda t: {k: t[k] for k in ("tested", LINKED, UNCLEAR, NOT_LINKED, "no_plan")}  # noqa: E731
    return {"date": s["date"], "patients": s["patients"], "first_patient": s["first_patient"],
            "pattern_version": s["pattern_version"], "real": pick(s["table"]["true_any"]),
            "false": pick(s["table"]["false_any"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=200)
    parser.add_argument("--workers", type=int, default=4)
    # The test's cut-offs were chosen on patients 0-199; the reported run uses patients it wasn't tuned on.
    parser.add_argument("--first", type=int, default=FIRST_UNTUNED)
    args = parser.parse_args()
    started = time.time()
    summary = run(args.patients, args.workers, args.first)
    out = ROOT / "evals"
    (out / "food_test.json").write_text(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2) + "\n",
                                       encoding="utf-8")
    web = ROOT / "apps" / "web" / "src" / "data" / "food_test.json"
    web.write_text(json.dumps(for_web(summary), indent=2) + "\n", encoding="utf-8")
    (out / "FOOD_TEST.md").write_text("# HappyGut evaluation: the 3-day food test\n\n" + markdown(summary), encoding="utf-8")
    print(markdown(summary))
    print(f"done in {time.time() - started:.0f}s: evals/food_test.json, evals/FOOD_TEST.md, {web.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
