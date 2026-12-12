"""Which diary mistake hurts most, and how fast patterns appear (team plan stream C; evals/MISTAKES.md).

Two questions, on the realistic ("hard mode") simulated patients of ``evaluate``:

1. **Which mistake hurts most.** Every patient's food triggers fire on the day's total dose, as in hard
   mode. We then switch on one diary mistake at a time (forgotten dishes, wrong blame, food beliefs,
   skipped calm days, plain food after a bad day, portion sizes logged wrong) and measure
   how many food triggers each Pattern Finder version still finds after 120 days, and how many false
   food links it reports. "All of them" is hard mode exactly, so its numbers match RESULTS.md section 1c.
2. **Learning curve.** With all the mistakes on, how many food triggers (and how many contributors of
   any kind) are found after 2, 4, 8, 12 and 16 weeks of diary, with a 95% interval from resampling
   patients, and how many patients have at least one of their food triggers found.

Everything here is simulated; no language model is involved.

    uv run python -m happygut_api.evaluate_mistakes             # 200 patients
    uv run python -m happygut_api.evaluate_mistakes --patients 40

Writes ``evals/mistakes.json``, ``evals/MISTAKES.md`` and two charts, ``evals/charts/mistakes.svg`` and
``evals/charts/learning_curve.svg``.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date

from happygut_engine import find_patterns
from happygut_engine.patterns import DEFAULT_PATTERN_CONFIG, LIKELY, PATTERNS_V02, PatternConfig
from happygut_engine.simulate import SimConfig, simulate

from .demo import build_menu
from .evaluate import (
    HARD_BEHAVIOUR, ROOT, SEEDS, dose_quantiles, food_candidates, hard_config, is_companion, patient_config, records,
)
from .knowledge import MemoryKnowledge

VERSIONS: dict[str, PatternConfig] = {"v0.1": DEFAULT_PATTERN_CONFIG, "v0.2": PATTERNS_V02}
DAYS = 120
WEEKS = (2, 4, 8, 12, 16)
BOOTSTRAP = 2000

# Every realism switch, off. A condition turns some of them back on.
# Portions always vary (small / normal / large), as in life; logging them wrong is the mistake.
OFF = {"portions": True, "forget_food_rate": 0.0, "portion_misreport_rate": 0.0, "false_blame_rate": 0.0,
       "calm_day_skip_rate": 0.0, "bland_after_bad_rate": 0.0}
BELIEFS = "beliefs"  # keeps the believed-bad dish hard mode drew for 40% of patients

# (key, English label, Bangla label, settings). Rates are the hard-mode ones.
CONDITIONS: tuple[tuple[str, str, str, dict], ...] = (
    ("clean", "No mistakes", "কোনো ভুল নেই", {}),
    ("wrong_portions", "Portion size logged wrong (30% of foods)", "পরিমাণ ভুল লেখা (৩০% খাবার)",
     {"portion_misreport_rate": 0.3}),
    ("forgotten", "Forgotten dishes (12% of foods)", "খাবার লিখতে ভুলে যাওয়া (১২%)",
     {"forget_food_rate": HARD_BEHAVIOUR["forget_food_rate"]}),
    ("wrong_blame", "Wrong food blamed (30% of bad days)", "ভুল খাবারকে দোষ দেওয়া (৩০% খারাপ দিন)",
     {"false_blame_rate": HARD_BEHAVIOUR["false_blame_rate"]}),
    ("beliefs", "A dish believed to be bad (40% of people)", "কোনো খাবার খারাপ বলে বিশ্বাস (৪০% মানুষ)",
     {BELIEFS: True}),
    ("skipped_calm", "Calm days skipped (10%)", "ভালো দিন বাদ পড়া (১০%)",
     {"calm_day_skip_rate": HARD_BEHAVIOUR["calm_day_skip_rate"]}),
    ("bland_after_bad", "Plain food after a bad day (40% of meals)", "খারাপ দিনের পর সাদামাটা খাবার (৪০%)",
     {"bland_after_bad_rate": HARD_BEHAVIOUR["bland_after_bad_rate"]}),
    ("all", "All of them (hard mode)", "সবগুলো একসাথে (হার্ড মোড)", {**HARD_BEHAVIOUR, BELIEFS: True}),
)
CURVE = "all"


def condition_config(hard: SimConfig, settings: dict) -> SimConfig:
    """The patient's hard-mode config with only the given mistakes switched on."""
    beliefs = settings.get(BELIEFS, False)
    fields = {**OFF, **{k: v for k, v in settings.items() if k != BELIEFS}}
    return replace(hard, **fields, belief_foods=hard.belief_foods if beliefs else frozenset(),
                   belief_mark_rate=hard.belief_mark_rate if beliefs else 0.0)


def score(results, truth: frozenset[str], in_flare: bool) -> dict:
    """Found / missed / false for one Pattern Finder run, as in ``evaluate.evaluate_patient``."""
    flagged = {r.factor for r in results if r.label == LIKELY}
    overlaps = {r.factor: r.overlaps_with for r in results}
    related = {f for f in flagged - truth if is_companion(f, truth, in_flare, overlaps[f])}
    false = flagged - truth - related
    food = lambda fs: sorted(f for f in fs if f.startswith("food:"))  # noqa: E731
    return {"hits": sorted(flagged & truth), "false": sorted(false), "food_hits": food(flagged & truth),
            "food_false": food(false)}


def run_patient(args: tuple) -> dict:
    i, menu, candidates, quantiles = args
    base, truth0 = patient_config(i, candidates)
    hard, truth = hard_config(i, base, truth0, menu, quantiles)
    by_name = {m.name: m for m in menu}
    in_flare = bool(hard.flare_windows)
    out: dict = {"patient": i, "truth": sorted(truth), "conditions": {}, "curve": {}}
    for key, _en, _bn, settings in CONDITIONS:
        config = condition_config(hard, settings)
        sim = simulate(config, menu)
        days = records(sim, by_name, config)
        out["conditions"][key] = {v: score(find_patterns(days, config=pc), truth, in_flare) for v, pc in VERSIONS.items()}
        if key == CURVE:
            for w in WEEKS:
                h = 7 * w
                part = records([s for s in sim if s.offset < h], by_name, replace(config, days=h))
                out["curve"][w] = score(find_patterns(part, config=PATTERNS_V02), truth, in_flare)
    return out


def interval(rows: list[tuple[int, int]], seed: int = 3) -> tuple[float, float]:
    """95% interval for sum(found) / sum(of) by resampling patients."""
    rng = random.Random(seed)
    stats = []
    for _ in range(BOOTSTRAP):
        sample = [rows[rng.randrange(len(rows))] for _ in rows]
        of = sum(o for _, o in sample)
        stats.append(sum(f for f, _ in sample) / of if of else 0.0)
    stats.sort()
    return round(stats[int(0.025 * BOOTSTRAP)], 3), round(stats[int(0.975 * BOOTSTRAP) - 1], 3)


def summarise(rows: list[dict], first: int) -> dict:
    food_truth = [sum(1 for f in r["truth"] if f.startswith("food:")) for r in rows]
    all_truth = [len(r["truth"]) for r in rows]
    n_food = sum(food_truth)
    conditions = []
    for key, en, bn, _settings in CONDITIONS:
        by_version = {}
        for v in VERSIONS:
            res = [r["conditions"][key][v] for r in rows]
            found = sum(len(x["food_hits"]) for x in res)
            by_version[v] = {
                "food_found": found, "food_of": n_food, "food_recall": round(found / n_food, 3) if n_food else None,
                "food_recall_interval": interval([(len(x["food_hits"]), t) for x, t in zip(res, food_truth)]),
                "false_food_reports": sum(len(x["food_false"]) for x in res),
                "patients_with_false_food_report": sum(1 for x in res if x["food_false"]),
                "all_found": sum(len(x["hits"]) for x in res), "all_of": sum(all_truth),
            }
        conditions.append({"key": key, "label": en, "label_bn": bn, **by_version})
    curve = []
    with_food = [(r, t) for r, t in zip(rows, food_truth) if t]
    for w in WEEKS:
        res = [r["curve"][w] for r in rows]
        food = [(len(x["food_hits"]), t) for x, t in zip(res, food_truth)]
        every = [(len(x["hits"]), t) for x, t in zip(res, all_truth)]
        curve.append({
            "weeks": w, "days": 7 * w,
            "food_found": sum(f for f, _ in food), "food_of": n_food,
            "food_recall": round(sum(f for f, _ in food) / n_food, 3) if n_food else None,
            "food_recall_interval": interval(food),
            "all_found": sum(f for f, _ in every), "all_of": sum(all_truth),
            "all_recall": round(sum(f for f, _ in every) / sum(all_truth), 3),
            "all_recall_interval": interval(every),
            "patients_with_a_food_trigger": len(with_food),
            "patients_with_one_found": sum(1 for r, _ in with_food if r["curve"][w]["food_hits"]),
            "false_food_reports": sum(len(x["food_false"]) for x in res),
        })
    return {"date": date.today().isoformat(), "patients": len(rows), "first_patient": first, "days": DAYS,
            "simulated_cohort": True, "versions": {v: pc.version for v, pc in VERSIONS.items()},
            "food_triggers": n_food, "contributors": sum(all_truth), "conditions": conditions, "curve": curve}


def run(patients: int, workers: int, first: int = 0) -> dict:
    knowledge = MemoryKnowledge.from_seeds(SEEDS)
    menu = build_menu(knowledge)
    candidates = food_candidates(menu)
    quantiles = dose_quantiles(menu)
    jobs = [(i, menu, candidates, quantiles) for i in range(first, first + patients)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(run_patient, jobs, chunksize=2))
    return summarise(rows, first)


# ---------------------------------------------------------------- report

def pct(x: float | None) -> str:
    return "–" if x is None else f"{round(100 * x)}%"


def markdown(s: dict) -> str:
    clean = next(c for c in s["conditions"] if c["key"] == "clean")
    lines = [
        "# HappyGut evaluation: diary mistakes and the learning curve",
        "",
        f"*{s['patients']} simulated patients (patients {s['first_patient']}-{s['first_patient'] + s['patients'] - 1}), "
        f"{s['days']} days each, run {s['date']} with `uv run python -m happygut_api.evaluate_mistakes`. "
        "Simulated data only; no language model is involved. The run is deterministic.*",
        "",
        "## 1. Which diary mistake hurts most",
        "",
        f"The same patients as hard mode (RESULTS.md section 1b): {s['food_triggers']} hidden food triggers, each firing "
        "when the day's total dose of a food component passes a personal threshold. Each row switches on one "
        "mistake and nothing else; the last row is hard mode with every mistake on. \"Found\" means the Pattern "
        "Finder calls the food a likely contributor after 120 days. A false food link is a food called likely "
        "with no hidden effect behind it.",
        "",
        "| Diary | v0.1 food triggers found | v0.2 food triggers found | v0.2, 95% interval | v0.2 false food links (patients) |",
        "|---|---|---|---|---|",
    ]
    for c in s["conditions"]:
        a, b = c["v0.1"], c["v0.2"]
        lo, hi = b["food_recall_interval"]
        lines.append(f"| {c['label']} | {a['food_found']} ({pct(a['food_recall'])}) | {b['food_found']} "
                     f"({pct(b['food_recall'])}) | {pct(lo)}-{pct(hi)} | {b['false_food_reports']} "
                     f"({b['patients_with_false_food_report']}) |")
    ranked = sorted((c for c in s["conditions"] if c["key"] not in ("clean", "all")),
                    key=lambda c: c["v0.2"]["food_found"])
    base = clean["v0.2"]["food_found"]
    by = {c["key"]: c for c in s["conditions"]}
    change = lambda c: f"{c['label'].lower()}: {base} → {c['v0.2']['food_found']} food triggers found"  # noqa: E731
    lines += [
        "",
        f"- **Ranked by v0.2 food triggers found** (fewest first): "
        + "; ".join(change(c) for c in ranked) + ".",
        f"- **Wrong blame and food beliefs barely move v0.2** ({by['wrong_blame']['v0.2']['food_found']} and "
        f"{by['beliefs']['v0.2']['food_found']} against {base}), because it ignores \"bothered me\" ticks and lets "
        f"symptom scores decide; they cost v0.1 more ({clean['v0.1']['food_found']} → {by['wrong_blame']['v0.1']['food_found']} "
        f"and {by['beliefs']['v0.1']['food_found']}). Mistakes that hide what was eaten (forgotten dishes, wrong "
        "portions, plainer food after bad days) cost both.",
        "- Every row has small, normal and large portions, as in life; only the listed mistake changes. "
        "\"Portion size logged wrong\" is not part of hard mode, so the last row doesn't include it.",
        "- Differences of a few triggers between rows are within the noise: compare the intervals.",
        "- The interval is a 95% bootstrap interval over patients (2,000 resamples): the spread you would expect "
        "from a different set of 200 simulated patients, not an interval for real people.",
        "",
        "## 2. Learning curve: how fast patterns appear",
        "",
        "Hard mode (every mistake on), Pattern Finder v0.2 (the version the app uses), the diary cut at each week.",
        "",
        "| Weeks of diary | Food triggers found | 95% interval | Patients with a food trigger who had one found | "
        "All contributors found (food and habits) | 95% interval | False food links |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in s["curve"]:
        lo, hi = p["food_recall_interval"]
        alo, ahi = p["all_recall_interval"]
        lines.append(f"| {p['weeks']} | {p['food_found']} of {p['food_of']} ({pct(p['food_recall'])}) | "
                     f"{pct(lo)}-{pct(hi)} | {p['patients_with_one_found']} of {p['patients_with_a_food_trigger']} | "
                     f"{p['all_found']} of {p['all_of']} ({pct(p['all_recall'])}) | {pct(alo)}-{pct(ahi)} | "
                     f"{p['false_food_reports']} |")
    lines += [
        "",
        "Habits (late nights, stress, exam weeks) are found sooner than foods: they happen on many days and are "
        "logged without error, while a food trigger needs enough high-dose days, logged correctly, before the "
        "model is 95% sure.",
        "",
        "## What this does and doesn't show",
        "",
        "- It shows which logging mistakes the method is sensitive to, on data where the answer is known, so the "
        "app can ask about the right things (for example, prompting for forgotten side dishes).",
        "- The mistake rates are our assumptions, not measured rates from real diaries.",
        "- Nothing here is evidence about real patients.",
        "",
        "Charts: `evals/charts/mistakes.svg`, `evals/charts/learning_curve.svg`.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=200)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Bangla and arrows on a Windows console
    started = time.time()
    summary = run(args.patients, args.workers, args.first)
    out = ROOT / "evals"
    (out / "mistakes.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "MISTAKES.md").write_text(markdown(summary), encoding="utf-8")
    from .charts import write_charts  # noqa: PLC0415

    paths = write_charts(summary, out / "charts")
    print(markdown(summary))
    print(f"done in {time.time() - started:.0f}s: evals/mistakes.json, evals/MISTAKES.md, "
          + ", ".join(str(p.relative_to(ROOT)) for p in paths))


if __name__ == "__main__":
    main()
