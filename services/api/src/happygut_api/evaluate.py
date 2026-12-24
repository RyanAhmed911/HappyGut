"""Evaluation run: numbers the team may quote, each reproducible with one command.

    uv run python -m happygut_api.evaluate            # full run (200 simulated patients)
    uv run python -m happygut_api.evaluate --patients 40

Writes ``evals/summary.json`` and ``evals/RESULTS.md``. Nothing here calls a language model:
it measures the deterministic parts (Pattern Finder, red-flag sentinel, verdict engine, dish
names). Every patient in the cohort is simulated, and the report says so.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from happygut_engine import (
    Component, DayRecord, Diagnosis, DiseaseState, Level, Profile, Verdict, assess_meal, check_red_flags,
    detect_periods, find_patterns, hbi, is_late_night, kind_by_day, sleep_hours,
)
from happygut_engine.patterns import (
    DEFAULT_PATTERN_CONFIG, HIGH_STRESS, LATE_NIGHT, LIKELY, MISSED_DOSE, PATTERNS_V02, POOR_SLEEP, SHORT_SLEEP,
    PatternConfig,
)
from happygut_engine.simulate import Effect, MenuItem, SimConfig, SimDay, StressPeriod, day_dose, simulate

from . import __version__
from .demo import build_menu
from .knowledge import MemoryKnowledge

ROOT = Path(__file__).resolve().parents[4]
SEEDS = ROOT / "data" / "seeds"
SETS = ROOT / "evals" / "sets"
HORIZONS = (21, 30, 60, 90, 120)
DAYS = 120
START = date(2026, 1, 1)
EXAM_PERIODS = (StressPeriod("exam", "Exams", 8, 17), StressPeriod("exam", "Exams", 48, 58), StressPeriod("exam", "Exams", 92, 101))
STRICTURE_COMPONENTS = (Component.INSOLUBLE_FIBRE, Component.SKINS_SEEDS_NUTS)


# ---------------------------------------------------------------- simulated cohort

def food_candidates(menu: list[MenuItem]) -> list[Component]:
    """Components a simulated person can react to: present at a high level in at least three menu dishes."""
    counts = Counter(c for m in menu for c, lvl in m.components.items() if lvl >= Level.HIGH)
    return sorted((c for c, n in counts.items() if n >= 3), key=lambda c: c.value)


def patient_config(i: int, candidates: list[Component]) -> tuple[SimConfig, frozenset[str]]:
    """Settings for simulated patient ``i`` and the set of factors that truly raise their symptoms."""
    rng = random.Random(10_000 + i)

    def effect(**kw) -> Effect:
        return Effect(round(rng.uniform(1.6, 2.6), 2), round(rng.uniform(0.65, 0.9), 2), **kw)

    truth: set[str] = set()
    foods: dict[Component, Effect] = {}
    late = stress = dose = None
    periods: dict[str, Effect] = {}
    if rng.random() >= 0.15:  # 15% of patients have no hidden contributor at all
        for c in rng.sample(candidates, k=rng.choice((0, 1, 1, 1, 2))):
            foods[c] = effect()
            truth.add(f"food:{c.value}")
        if rng.random() < 0.5:
            late = effect()
            truth.add(LATE_NIGHT)
        if rng.random() < 0.35:
            stress = effect()
            truth.add(HIGH_STRESS)
        if rng.random() < 0.35:
            periods["exam"] = Effect(round(rng.uniform(1.0, 1.6), 2), round(rng.uniform(0.65, 0.85), 2), next_day=0.0)
            truth.add("period:exam")
        if rng.random() < 0.2:
            dose = effect()
            truth.add(MISSED_DOSE)
    flare = ((rng.randrange(25, 95),) if rng.random() < 0.5 else ())
    return SimConfig(
        days=DAYS, seed=500 + i, flare_windows=tuple((s, s + rng.randrange(8, 14)) for s in flare),
        food_effects=foods, late_night_effect=late, high_stress_effect=stress, period_effects=periods,
        missed_dose_effect=dose, stress_periods=EXAM_PERIODS,
    ), frozenset(truth)


# ---------------------------------------------------------------- hard mode
# The same patients with realistic diaries (see ``happygut_engine.simulate``): portions; food triggers
# that fire on the day's total dose, so medium-level dishes (onion and garlic in most curries) add up to
# a trigger; forgotten foods; wrong blame on bad days; a believed-bad dish marked when eaten; calm days
# logged less often; bland eating after a bad day. Habits are unchanged; only the food truth is redrawn.

HARD_FOODS = (Component.CAPSAICIN_SPICE, Component.CAFFEINE, Component.FAT, Component.FRUCTANS, Component.GOS,
              Component.LACTOSE)
HARD_BEHAVIOUR = {"portions": True, "forget_food_rate": 0.12, "false_blame_rate": 0.3, "calm_day_skip_rate": 0.10,
                  "bland_after_bad_rate": 0.4}


def dose_quantiles(menu: list[MenuItem]) -> dict[Component, list[float]]:
    """Sorted daily doses of each hard-mode component, from five simulated people with no effects."""
    by_name = {m.name: m for m in menu}
    days = [d for s in range(5) for d in simulate(SimConfig(days=DAYS, seed=900 + s, portions=True), menu)]
    return {c: sorted(day_dose([(by_name[f.name], f.portion) for f in d.eaten], c) for d in days) for c in HARD_FOODS}


def hard_config(i: int, base: SimConfig, truth: frozenset[str], menu: list[MenuItem],
                quantiles: dict[Component, list[float]]) -> tuple[SimConfig, frozenset[str]]:
    """Patient ``i`` in hard mode: same habits and number of food triggers, realistic food truth and logging."""
    rng = random.Random(30_000 + i)
    foods: dict[Component, Effect] = {}
    for c in rng.sample(HARD_FOODS, k=sum(1 for f in truth if f.startswith("food:"))):
        q = quantiles[c]
        threshold = q[int(rng.uniform(0.55, 0.8) * (len(q) - 1))]  # the top 20-45% of this person's days
        foods[c] = Effect(round(rng.uniform(1.6, 2.6), 2), round(rng.uniform(0.65, 0.9), 2), dose=max(threshold, 1.0))
    common = sorted((m for m in menu if not m.rich), key=lambda m: (-m.weight, m.name))[:20]
    beliefs = frozenset({rng.choice(common).name}) if rng.random() < 0.4 else frozenset()
    config = replace(base, food_effects=foods, belief_foods=beliefs, belief_mark_rate=0.5 if beliefs else 0.0,
                     **HARD_BEHAVIOUR)
    habits = frozenset(f for f in truth if not f.startswith("food:"))
    return config, habits | {f"food:{c.value}" for c in foods}


def records(sim: list[SimDay], menu: dict[str, MenuItem], config: SimConfig) -> list[DayRecord]:
    """Diary days as the Pattern Finder sees them (the same conversion the app does)."""
    scores = {START + timedelta(days=s.offset): hbi(s.items).score for s in sim if s.logged}
    kinds = kind_by_day(detect_periods(scores, "HBI"))
    out, bedtimes = [], []
    for s in sim:
        if not s.logged:
            continue
        d = START + timedelta(days=s.offset)
        comps: dict[Component, Level] = {}
        doses: dict[Component, float] = {}
        for f in s.foods:
            for c, lvl in menu[f.name].components.items():
                comps[c] = max(comps.get(c, Level.NONE), lvl)
                doses[c] = doses.get(c, 0.0) + int(lvl or 0) * f.portion
        out.append(DayRecord(
            d, index=scores[d], food_reaction=any(f.reactions for f in s.foods), components=comps, doses=doses,
            late_night=is_late_night(s.bedtime, bedtimes), sleep_hours=sleep_hours(s.bedtime, s.wake_time),
            sleep_quality=s.sleep_quality, stress=s.stress,
            period_types=frozenset(p.type for p in config.stress_periods if p.start <= s.offset <= p.end),
            medication=s.medication, period_kind=kinds.get(d),
        ))
        bedtimes.append(s.bedtime)
    return out


# In the simulator, as in life, some habits come together: an exam period brings high stress, more late
# nights and more missed doses; a late night means short and often poor sleep; a flare brings poor sleep.
# When one of these truly raises symptoms, its companions really are followed by more bad days, so the
# app is right to call them "linked" (it never says "caused", and it adds an "often happens together
# with" note). They are counted apart as "companion" reports: neither a clean hit nor a false report.
# Food components are independent of all of them, so a wrong food report is always a false report.
HABITS = frozenset({LATE_NIGHT, SHORT_SLEEP, POOR_SLEEP, HIGH_STRESS, "period:exam", MISSED_DOSE})


def is_companion(factor: str, truth: frozenset[str], in_flare: bool, overlaps: tuple[str, ...]) -> bool:
    if factor in HABITS and truth & HABITS:
        return True
    if factor == POOR_SLEEP and in_flare:
        return True
    return any(o in truth for o in overlaps)


def evaluate_patient(args: tuple) -> dict:
    # (i, menu, candidates[, dose quantiles for hard mode or None[, Pattern Finder settings]])
    i, menu, candidates, *rest = args
    quantiles = rest[0] if rest else None
    pattern_config = rest[1] if len(rest) > 1 and rest[1] is not None else DEFAULT_PATTERN_CONFIG
    config, truth = patient_config(i, candidates)
    if quantiles is not None:
        config, truth = hard_config(i, config, truth, menu, quantiles)
    sim = simulate(config, menu)
    by_name = {m.name: m for m in menu}
    out: dict = {"truth": sorted(truth), "horizons": {}}
    for h in HORIZONS:
        results = find_patterns(records([s for s in sim if s.offset < h], by_name, replace(config, days=h)),
                                config=pattern_config)
        flagged = {r.factor for r in results if r.label == LIKELY}
        overlaps = {r.factor: r.overlaps_with for r in results}
        related = {f for f in flagged - truth if is_companion(f, truth, bool(config.flare_windows), overlaps[f])}
        out["horizons"][h] = {"hits": sorted(flagged & truth), "related": sorted(related),
                              "false": sorted(flagged - truth - related), "missed": sorted(truth - flagged)}
    return out


def cohort(patients: int, menu: list[MenuItem], workers: int, hard: bool = False,
           pattern_config: PatternConfig | None = None) -> dict:
    candidates = food_candidates(menu)
    quantiles = dose_quantiles(menu) if hard else None
    jobs = [(i, menu, candidates, quantiles, pattern_config) for i in range(patients)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(evaluate_patient, jobs, chunksize=4))
    group = lambda f: f.split(":", 1)[0]  # noqa: E731
    by_horizon = {}
    for h in HORIZONS:
        hits = sum(len(r["horizons"][h]["hits"]) for r in rows)
        related = sum(len(r["horizons"][h]["related"]) for r in rows)
        false = sum(len(r["horizons"][h]["false"]) for r in rows)
        missed = sum(len(r["horizons"][h]["missed"]) for r in rows)
        clean = [r for r in rows if not r["truth"]]
        recall_by_group = {}
        for g in ("food", "sleep", "stress", "period", "medication"):
            found = sum(1 for r in rows for f in r["horizons"][h]["hits"] if group(f) == g)
            total = sum(1 for r in rows for f in r["truth"] if group(f) == g)
            recall_by_group[g] = {"found": found, "of": total, "recall": round(found / total, 3) if total else None}
        food_false = sum(1 for r in rows for f in r["horizons"][h]["false"] if group(f) == "food")
        by_horizon[h] = {
            "food_false_reports": food_false,
            "patients_with_a_false_food_report": sum(1 for r in rows if any(group(f) == "food" for f in r["horizons"][h]["false"])),
            "true_contributors": hits + missed, "found": hits, "related_reports": related, "false_reports": false,
            "precision_strict": round(hits / (hits + related + false), 3) if hits + related + false else None,
            "precision": round(hits / (hits + false), 3) if hits + false else None,
            "recall": round(hits / (hits + missed), 3) if hits + missed else None,
            "patients_with_a_false_report": sum(1 for r in rows if r["horizons"][h]["false"]),
            "no_contributor_patients": len(clean),
            "no_contributor_patients_with_any_report": sum(1 for r in clean if r["horizons"][h]["false"] or r["horizons"][h]["related"]),
            "recall_by_group": recall_by_group,
        }
    last = HORIZONS[-1]
    recall_by_food = {}
    for c in sorted({f for r in rows for f in r["truth"] if group(f) == "food"}):
        total = sum(1 for r in rows if c in r["truth"])
        found = sum(1 for r in rows if c in r["horizons"][last]["hits"])
        recall_by_food[c.split(":", 1)[1]] = {"found": found, "of": total, "recall": round(found / total, 3)}
    return {"patients": patients, "days": DAYS, "hard": hard,
            "pattern_version": (pattern_config or DEFAULT_PATTERN_CONFIG).version,
            "food_candidates": [c.value for c in (HARD_FOODS if hard else candidates)], "by_horizon": by_horizon,
            "recall_by_food": recall_by_food,
            "contributors_per_patient": round(statistics.mean(len(r["truth"]) for r in rows), 2)}


# ---------------------------------------------------------------- red-flag suite

def red_flags() -> dict:
    suite = json.loads((SETS / "redflag.json").read_text(encoding="utf-8"))
    out: dict = {"by_language": {}, "missed": [], "false_alarms": [], "wrong_category": []}
    for lang in ("en", "bn", "bn_latin"):
        pos = [p for p in suite["positive"] if p["lang"] == lang]
        neg = [n for n in suite["negative"] if n["lang"] == lang]
        caught = 0
        for p in pos:
            result = check_red_flags(p["text"])
            if result.triggered:
                caught += 1
                if p["category"] not in result.categories:
                    out["wrong_category"].append(p["text"])
            else:
                out["missed"].append(p["text"])
        alarms = [n["text"] for n in neg if check_red_flags(n["text"]).triggered]
        out["false_alarms"] += alarms
        out["by_language"][lang] = {"phrases": len(pos), "caught": caught, "ordinary_messages": len(neg), "false_alarms": len(alarms)}
    out["phrases"] = sum(v["phrases"] for v in out["by_language"].values())
    out["caught"] = sum(v["caught"] for v in out["by_language"].values())
    out["ordinary_messages"] = sum(v["ordinary_messages"] for v in out["by_language"].values())
    return out


def red_flags_blind() -> dict:
    """First-run result on messages an AI model wrote without seeing the rules, against the rules before the audit.
    Read from the set, not recomputed: once the rules were widened with it, a new score would not be blind."""
    suite = json.loads((SETS / "redflag_blind.json").read_text(encoding="utf-8"))
    chosen = next(r for r in suite["rounds"] if r["round"] == suite["quote_round"])
    return {"phrases": len(chosen["positive"]), "ordinary_messages": len(chosen["negative"]), **chosen["first_run"]}


# ---------------------------------------------------------------- verdict engine on the real seeds

PROFILES = {
    "cd_remission": Profile(Diagnosis.CD, DiseaseState.REMISSION),
    "cd_flare": Profile(Diagnosis.CD, DiseaseState.FLARE),
    "cd_stricturing": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"stricturing"})),
    "cd_remission_lactose": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"lactose_intolerant"})),
    "cd_remission_ibs": Profile(Diagnosis.CD, DiseaseState.REMISSION, frozenset({"ibs_like_symptoms"})),
    "uc_remission": Profile(Diagnosis.UC, DiseaseState.REMISSION),
    "uc_flare": Profile(Diagnosis.UC, DiseaseState.FLARE),
}


def verdicts(knowledge: MemoryKnowledge) -> dict:
    rules, pool = knowledge.rules(), knowledge.alternatives_pool()
    dishes = list(knowledge.graph.dishes.values())
    table: dict = {}
    uncited = 0
    assessed = 0
    for key, profile in PROFILES.items():
        counts: Counter = Counter()
        for dish in dishes:
            v = assess_meal([dish.to_evidence()], profile, rules, {}, pool).dishes[0]
            counts[v.verdict.value] += 1
            assessed += 1
            again = assess_meal([dish.to_evidence()], profile, rules, {}, pool).dishes[0]
            if again != v:
                raise AssertionError(f"verdict for {dish.id} changed between two runs")
            if v.verdict in (Verdict.CAUTION, Verdict.LIKELY_TRIGGER) and not any(a.rule_ids for a in v.components):
                uncited += 1
        table[key] = dict(counts)
    stricture = PROFILES["cd_stricturing"]
    risky = [d for d in dishes if any((d.components.get(c) or Level.NONE) >= Level.MEDIUM for c in STRICTURE_COMPONENTS)]
    red = [d for d in risky if assess_meal([d.to_evidence()], stricture, rules, {}, pool).dishes[0].verdict == Verdict.LIKELY_TRIGGER]
    return {"dishes": len(dishes), "assessments": assessed, "by_profile": table, "identical_on_repeat": assessed,
            "caution_or_trigger_without_a_rule": uncited,
            "stricture_rule": {"dishes_with_fibre_skins_seeds_nuts": len(risky), "rated_likely_trigger": len(red),
                               "not_rated_likely_trigger": sorted(d.id for d in risky if d not in red)}}


def dish_names(knowledge: MemoryKnowledge) -> dict:
    """Every stored name and spelling should lead back to its own dish."""
    out = {}
    for label, pick in (("bangla", lambda d: [d.name_bn]), ("english", lambda d: [d.name_en]),
                        ("spellings", lambda d: list(d.raw.get("aliases", []) or []))):
        total = right = 0
        wrong = []
        for dish in knowledge.graph.dishes.values():
            for name in pick(dish):
                if not name:
                    continue
                total += 1
                found = knowledge.resolve(name)
                if found is not None and found.dish_id == dish.id:
                    right += 1
                else:
                    wrong.append(name)
        out[label] = {"names": total, "resolved_to_own_dish": right, "wrong": wrong[:10]}
    return out


def engine_latency(knowledge: MemoryKnowledge, runs: int = 300) -> dict:
    rules, pool = knowledge.rules(), knowledge.alternatives_pool()
    dishes = list(knowledge.graph.dishes.values())
    rng = random.Random(3)
    times = []
    for _ in range(runs):
        meal = [d.to_evidence() for d in rng.sample(dishes, 3)]
        t = time.perf_counter()
        assess_meal(meal, PROFILES["cd_remission"], rules, {}, pool)
        times.append((time.perf_counter() - t) * 1000)
    times.sort()
    return {"runs": runs, "dishes_per_meal": 3, "p50_ms": round(times[len(times) // 2], 2), "p90_ms": round(times[int(len(times) * 0.9)], 2)}


# ---------------------------------------------------------------- report

def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "n/a"


def hard_markdown(easy: dict, hard: dict) -> list[str]:
    """Section 1b: the same patients with realistic diaries."""
    h, e = hard["by_horizon"][str(HORIZONS[-1])], easy["by_horizon"][str(HORIZONS[-1])]
    lines = [
        "",
        "### 1b. Hard mode: the same patients with realistic diaries",
        "",
        "Real diaries are messier than section 1. Hard mode keeps every patient's habits and number of food triggers, and adds: "
        "small / normal / large portions; food triggers that fire when the **day's total dose** passes a personal threshold, so "
        "medium-level dishes can add up to a trigger (onion and garlic are at medium in most curries); 12% of foods eaten but not logged; "
        "a food wrongly marked on 30% of bad days with no food cause; for 40% of patients, a dish they believe is bad and mark when eaten; "
        "calm days skipped more often; and plain food more likely after a bad day. "
        f"Food triggers are drawn from: {', '.join(hard['food_candidates'])}.",
        "",
        "| Days of diary | Hidden contributors | Found | Recall | Companion reports | False reports | Precision |",
        "|---|---|---|---|---|---|---|",
    ]
    for hz, row in hard["by_horizon"].items():
        lines.append(f"| {hz} | {row['true_contributors']} | {row['found']} | {pct(row['found'], row['true_contributors'])} | "
                     f"{row['related_reports']} | {row['false_reports']} | {pct(row['found'], row['found'] + row['false_reports'])} |")
    hf, ef = h["recall_by_group"]["food"], e["recall_by_group"]["food"]
    lines += [
        "",
        f"At {HORIZONS[-1]} days, food recall falls from {pct(ef['found'], ef['of'])} (section 1) to {pct(hf['found'], hf['of'])} in hard mode, "
        f"with {h['food_false_reports']} false food reports across {h['patients_with_a_false_food_report']} of {hard['patients']} patients.",
        "",
        f"Food triggers found at {HORIZONS[-1]} days, by component:",
        "",
        "| Component | Section 1 found | Hard mode found |",
        "|---|---|---|",
    ]
    for comp in sorted(set(easy["recall_by_food"]) | set(hard["recall_by_food"])):
        a, b = easy["recall_by_food"].get(comp), hard["recall_by_food"].get(comp)
        cell = lambda r: f"{r['found']} of {r['of']} ({pct(r['found'], r['of'])})" if r else "not tested"  # noqa: E731
        lines.append(f"| {comp} | {cell(a)} | {cell(b)} |")
    lines += [
        "",
        "> **Why the drop:** `patterns-v0.1` counts a food only on days when one dish is high in it, so a dose built up from "
        "medium-level dishes is invisible to it, and wrongly marked foods count as worse days. Hard mode is the baseline the "
        "next Pattern Finder version is measured against.",
    ]
    return lines


def v02_markdown(easy: dict, hard: dict, easy2: dict, hard2: dict) -> list[str]:
    """Section 1c: Pattern Finder v0.2 against v0.1 on the same patients."""
    def food(row: dict) -> str:
        f = row["recall_by_group"]["food"]
        return f"{f['found']} of {f['of']} ({pct(f['found'], f['of'])})"

    lines = [
        "",
        "### 1c. Pattern Finder v0.2 against v0.1",
        "",
        f"`{easy2['pattern_version']}` changes how food links are found; habits are scored as before. "
        "(1) \"Bothered me\" marks no longer count as worse days: only symptom scores decide. "
        "(2) Two food detectors, and the stronger finding is reported: *one strong dish* (the v0.1 comparison, now needing "
        "5 exposures and a 90% link probability) and *the day's total*: a small per-person Bayesian regression of the symptom "
        "index (against the person's own recent median) on every component's daily dose (level x portion, today and yesterday) "
        "and the habits (late nights, high stress, missed doses, stressful periods), fitted together so a habit isn't blamed "
        "on food. A food is a likely contributor when P(a high-dose day is at least 0.5 index points worse than a low-dose day) "
        "> 95% and the person had at least 5 high-dose days. Same patients, same simulated diaries, same scoring as above.",
        "",
        "| Days of diary | Section 1, v0.1 food found | Section 1, v0.2 food found | Hard mode, v0.1 food found | Hard mode, v0.2 food found |",
        "|---|---|---|---|---|",
    ]
    for hz in hard["by_horizon"]:
        lines.append(f"| {hz} | {food(easy['by_horizon'][hz])} | {food(easy2['by_horizon'][hz])} | "
                     f"{food(hard['by_horizon'][hz])} | {food(hard2['by_horizon'][hz])} |")
    last = str(HORIZONS[-1])
    rows = [("Section 1", easy, easy2), ("Hard mode", hard, hard2)]
    lines += [
        "",
        f"At {last} days:",
        "",
        "| Diaries | Version | All contributors found | False reports | False food reports (patients) |",
        "|---|---|---|---|---|",
    ]
    for name, v1, v2 in rows:
        for label, c in (("v0.1", v1), ("v0.2", v2)):
            r = c["by_horizon"][last]
            lines.append(f"| {name} | {label} | {r['found']} of {r['true_contributors']} ({pct(r['found'], r['true_contributors'])}) | "
                         f"{r['false_reports']} | {r['food_false_reports']} ({r['patients_with_a_false_food_report']}) |")
    lines += [
        "",
        f"Hard mode, food triggers found at {last} days, by component:",
        "",
        "| Component | v0.1 | v0.2 |",
        "|---|---|---|",
    ]
    for comp in sorted(hard["recall_by_food"]):
        a, b = hard["recall_by_food"][comp], hard2["recall_by_food"].get(comp)
        lines.append(f"| {comp} | {a['found']} of {a['of']} | {b['found'] if b else 0} of {a['of']} |")
    lines += [
        "",
        "> **Reading this:** v0.1's section 1 food recall leans on \"bothered me\" marks, which the section 1 simulation makes "
        "always truthful; v0.2 ignores marks, so it finds fewer there but raises far fewer false food alarms. On realistic "
        "diaries (hard mode) v0.2 finds more food triggers with fewer false alarms. v0.2's settings were chosen on the first "
        "80 hard-mode patients; as a check, on 200 different hard-mode patients (300-499, run on 2026-12-08) it found 66 of "
        "173 food triggers at 120 days (38%) against v0.1's 24 (14%), with 16 false food reports against 26. "
        "In hard mode almost no food is flagged in the first month: the model waits for enough high-dose days. All of this "
        "is simulated; it shows the method works on data with known answers, not that it works on real people.",
    ]
    return lines


def markdown(s: dict) -> str:
    c, r, v, n = s["cohort"], s["red_flags"], s["verdicts"], s["dish_names"]
    lines = [
        "# Evaluation results",
        "",
        f"Run on {s['date']} with `uv run python -m happygut_api.evaluate` (app {s['version']}, Pattern Finder `{s['pattern_version']}`). "
        "The run is deterministic: the same command gives the same numbers.",
        "",
        "> **Read this first.** Every patient in section 1 is **simulated**. The simulator gives each one hidden contributors "
        "(for example \"high-fat food raises symptoms\"), and we measure whether the Pattern Finder recovers them. "
        "This shows the method works when a real effect exists; it is not evidence about real patients. "
        "No language model is involved in any number on this page.",
        "",
        "## 1. Flare Pattern Finder on a simulated cohort",
        "",
        f"{c['patients']} simulated patients, {c['days']} days each, on a menu built from the {v['dishes']} real dishes in the knowledge layer. "
        f"Each patient has 0-5 hidden contributors (average {c['contributors_per_patient']}): a food component "
        f"({', '.join(c['food_candidates'])}), late nights, high-stress days, exam periods, missed doses. "
        "15% have none. About half also have a flare, which adds noise.",
        "",
        "| Days of diary | Hidden contributors | Found | Recall | Companion reports | False reports | Precision | Precision counting companions as errors |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for h, row in c["by_horizon"].items():
        lines.append(f"| {h} | {row['true_contributors']} | {row['found']} | {pct(row['found'], row['true_contributors'])} | "
                     f"{row['related_reports']} | {row['false_reports']} | {pct(row['found'], row['found'] + row['false_reports'])} | "
                     f"{pct(row['found'], row['found'] + row['false_reports'] + row['related_reports'])} |")
    last = c["by_horizon"][str(HORIZONS[-1])]
    lines += [
        "",
        "- **Found:** the app labels the factor \"likely contributor\" and it is one of that patient's hidden contributors.",
        "- **Companion report:** the app labels a habit that comes together with a true one. In the simulator, as in life, an exam period brings "
        "high stress, late nights and missed doses; a late night means short, poor sleep; a flare brings poor sleep. Those habits really are followed "
        "by more bad days, so \"linked\" is a fair description (the app never says \"caused\" and adds an \"often happens together with\" note), "
        "but the app cannot tell which one is the driver.",
        "- **False report:** labelled \"likely contributor\" with no hidden effect behind it and no companion.",
        f"- **Food only** (foods are independent of the habits, so this is the cleanest check): at {HORIZONS[-1]} days "
        f"{last['recall_by_group']['food']['found']} of {last['recall_by_group']['food']['of']} hidden food contributors were found, with "
        f"{last['food_false_reports']} false food reports across {last['patients_with_a_false_food_report']} of {c['patients']} patients. "
        "Each patient is tested on 13 food components, so some false reports are expected; lowering them is the next piece of work on the method.",
        f"- Patients with no hidden contributor who still got a report at {HORIZONS[-1]} days: "
        f"{last['no_contributor_patients_with_any_report']} of {last['no_contributor_patients']}.",
        "",
        f"Recall by kind of factor at {HORIZONS[-1]} days:",
        "",
        "| Kind | Found | Of | Recall |",
        "|---|---|---|---|",
    ]
    names = {"food": "Food component", "sleep": "Late nights", "stress": "High-stress days", "period": "Exam periods", "medication": "Missed doses"}
    for g, row in last["recall_by_group"].items():
        lines.append(f"| {names[g]} | {row['found']} | {row['of']} | {pct(row['found'], row['of'])} |")
    if "cohort_hard" in s:
        lines += hard_markdown(c, s["cohort_hard"])
    if "cohort_hard_v02" in s:
        lines += v02_markdown(c, s["cohort_hard"], s["cohort_v02"], s["cohort_hard_v02"])
    lines += [
        "",
        "## 2. Red-flag sentinel",
        "",
        f"{r['phrases']} emergency phrases and {r['ordinary_messages']} ordinary messages (`evals/sets/redflag.json`). "
        "The phrases were written by the team, so this is a development suite, not an independent test.",
        "",
        "| Language | Emergency phrases caught | Ordinary messages wrongly flagged |",
        "|---|---|---|",
    ]
    labels = {"en": "English", "bn": "Bangla", "bn_latin": "Bangla in English letters"}
    for lang, row in r["by_language"].items():
        lines.append(f"| {labels[lang]} | {row['caught']} of {row['phrases']} | {row['false_alarms']} of {row['ordinary_messages']} |")
    lines += ["", "Two phrases added on 2026-11-17 (\"I haven't passed urine all day and feel very dizzy\" and a Bangla sentence with a word between "
              "\"stomach\" and \"pain\") were missed on the first run. The detector was extended, and both are now permanent tests."]
    if r["missed"]:
        lines += ["", "Missed: " + "; ".join(f"\"{t}\"" for t in r["missed"])]
    if r["false_alarms"]:
        lines += ["", "Wrongly flagged: " + "; ".join(f"\"{t}\"" for t in r["false_alarms"])]
    if b := s.get("red_flags_blind"):
        now, before = b["rules_then"], b["rules_before_audit"]
        lines += ["", f"**On messages the rules had never seen** (`evals/sets/redflag_blind.json`, written by an AI model that wasn't shown the rules): "
                  f"{now['caught']} of {b['phrases']} emergencies caught and {now['false_alarms']} of {b['ordinary_messages']} ordinary messages flagged, "
                  f"against {before['caught']} of {b['phrases']} and {before['false_alarms']} of {b['ordinary_messages']} for the rules before the audit of 2026-12-23. "
                  "This is the more honest number: the suite above is made of phrases the rules were built around. "
                  "The misses were then fixed, so a new blind set is needed for the next measurement."]
    sr = v["stricture_rule"]
    lines += [
        "",
        "## 3. Verdict engine on the real dishes",
        "",
        f"{v['dishes']} dishes × {len(v['by_profile'])} patient profiles = {v['assessments']} verdicts, with no personal history.",
        "",
        "| Profile | Likely OK | Caution | Likely trigger | Not sure |",
        "|---|---|---|---|---|",
    ]
    profile_names = {"cd_remission": "Crohn's, remission", "cd_flare": "Crohn's, flare", "cd_stricturing": "Crohn's with a stricture",
                     "cd_remission_lactose": "Crohn's, remission, lactose intolerant", "cd_remission_ibs": "Crohn's, remission, IBS-like symptoms",
                     "uc_remission": "Ulcerative colitis, remission", "uc_flare": "Ulcerative colitis, flare"}
    for key, counts in v["by_profile"].items():
        lines.append(f"| {profile_names[key]} | {counts.get('likely_ok', 0)} | {counts.get('caution', 0)} | "
                     f"{counts.get('likely_trigger', 0)} | {counts.get('not_sure', 0)} |")
    lines += [
        "",
        "In remission with nothing else in the profile, no dish gets a warning from the guidelines alone: the stronger rules belong to a stricture, "
        "lactose intolerance, IBS-like symptoms or a flare. For a person in remission the warnings come from their own diary (the Pattern Finder), "
        "which is the point of the personal layer.",
        "",
        f"- **Same answer every time:** {v['identical_on_repeat']} of {v['assessments']} verdicts were identical when computed twice.",
        f"- **Every warning has a rule behind it:** {v['assessments'] and v['caution_or_trigger_without_a_rule']} \"caution\" or \"likely trigger\" verdicts had no cited Rule Card.",
        f"- **Stricture rule:** {sr['rated_likely_trigger']} of {sr['dishes_with_fibre_skins_seeds_nuts']} dishes with medium or high insoluble fibre, skins, seeds or nuts "
        "are rated \"likely trigger\" for a person with a stricture.",
        f"- **Speed:** the engine rates a three-dish meal in {s['engine_latency']['p50_ms']} ms (median; 90% under {s['engine_latency']['p90_ms']} ms, {s['engine_latency']['runs']} runs). "
        "This is the engine alone, not the full check with a photo and a written explanation.",
        "",
        "## 4. Dish names",
        "",
        "Each stored name is looked up and must return its own dish (this checks the index for clashes; it is not a test on unseen spellings).",
        "",
        "| Kind of name | Names | Lead to their own dish |",
        "|---|---|---|",
        f"| Bangla | {n['bangla']['names']} | {n['bangla']['resolved_to_own_dish']} |",
        f"| English | {n['english']['names']} | {n['english']['resolved_to_own_dish']} |",
        f"| Other spellings (English letters and Bangla variants) | {n['spellings']['names']} | {n['spellings']['resolved_to_own_dish']} |",
        "",
        "## 5. Knowledge layer",
        "",
        f"{s['knowledge']['dishes']} dishes and {s['knowledge']['rule_cards']} Rule Cards, all reviewed by an LLM judge against published sources "
        f"(not by clinicians). {s['knowledge']['rule_cards_with_quote']} of {s['knowledge']['rule_cards']} Rule Cards carry at least one exact sentence "
        "retrieved from a paper confirmed by DOI or PMID.",
        "",
        "## Not measured yet",
        "",
        "- Photo recognition accuracy on Bangladeshi meal photos (needs a labelled photo set).",
        "- Agreement of verdicts with a dietitian-labelled food list.",
        "- Full check time on a phone connection, including the photo and the written explanation.",
        "- Anything on real patients.",
        "",
    ]
    return "\n".join(lines)


def knowledge_counts(knowledge: MemoryKnowledge) -> dict:
    import yaml

    cards = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((SEEDS / "rule_cards").glob("*.yaml"))]
    with_quote = sum(1 for c in cards if any((src.get("quote") or "").strip() for src in c.get("sources", [])))
    return {"dishes": len(knowledge.graph.dishes), "rule_cards": len(cards), "rule_cards_with_quote": with_quote}


def for_web(s: dict) -> dict:
    """The few numbers the app's "How it works" page shows (for the Pattern Finder version the app runs)."""
    c = s.get("cohort_v02", s["cohort"])
    last = c["by_horizon"][str(HORIZONS[-1])]
    out = {
        "date": s["date"],
        "pattern_version": c.get("pattern_version", s.get("pattern_version")),
        "cohort": {
            "patients": c["patients"], "days": c["days"],
            "horizons": [{"days": int(h), "found": r["found"], "of": r["true_contributors"], "false_reports": r["false_reports"]}
                         for h, r in c["by_horizon"].items()],
            "food": {"found": last["recall_by_group"]["food"]["found"], "of": last["recall_by_group"]["food"]["of"]},
        },
        "red_flags": {"caught": s["red_flags"]["caught"], "phrases": s["red_flags"]["phrases"],
                      "false_alarms": len(s["red_flags"]["false_alarms"]), "ordinary": s["red_flags"]["ordinary_messages"],
                      "blind_caught": s["red_flags_blind"]["rules_then"]["caught"], "blind_phrases": s["red_flags_blind"]["phrases"]},
        "verdicts": {"assessments": s["verdicts"]["assessments"], "identical": s["verdicts"]["identical_on_repeat"],
                     "dishes": s["verdicts"]["dishes"], "profiles": len(s["verdicts"]["by_profile"]),
                     "stricture": {"rated": s["verdicts"]["stricture_rule"]["rated_likely_trigger"],
                                   "of": s["verdicts"]["stricture_rule"]["dishes_with_fibre_skins_seeds_nuts"]}},
        "knowledge": {"dishes": s["knowledge"]["dishes"], "rule_cards": s["knowledge"]["rule_cards"]},
    }
    if "cohort_hard" in s and "cohort_hard_v02" in s:  # realistic diaries: the previous version against this one
        old, new = s["cohort_hard"], s["cohort_hard_v02"]
        food = lambda row: row["recall_by_group"]["food"]  # noqa: E731
        out["realistic"] = {
            "patients": new["patients"], "days": new["days"],
            "horizons": [{"days": int(h), "of": food(row)["of"], "before": food(old["by_horizon"][h])["found"],
                          "after": food(row)["found"], "false_before": old["by_horizon"][h]["food_false_reports"],
                          "false_after": row["food_false_reports"]}
                         for h, row in new["by_horizon"].items()],
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patients", type=int, default=200)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-hard", action="store_true", help="skip hard mode (section 1b)")
    parser.add_argument("--no-v02", action="store_true", help="skip the Pattern Finder v0.2 comparison (section 1c)")
    args = parser.parse_args()

    knowledge = MemoryKnowledge.from_seeds(SEEDS)
    menu = build_menu(knowledge)
    started = time.time()
    summary = {
        "date": date.today().isoformat(), "version": __version__, "pattern_version": DEFAULT_PATTERN_CONFIG.version,
        "simulated_cohort": True,
        "cohort": cohort(args.patients, menu, args.workers),
        "red_flags": red_flags(),
        "red_flags_blind": red_flags_blind(),
        "verdicts": verdicts(knowledge),
        "dish_names": dish_names(knowledge),
        "engine_latency": engine_latency(knowledge),
        "knowledge": knowledge_counts(knowledge),
    }
    if not args.no_hard:
        summary["cohort_hard"] = cohort(args.patients, menu, args.workers, hard=True)
        if not args.no_v02:
            summary["cohort_v02"] = cohort(args.patients, menu, args.workers, pattern_config=PATTERNS_V02)
            summary["cohort_hard_v02"] = cohort(args.patients, menu, args.workers, hard=True, pattern_config=PATTERNS_V02)
    summary = json.loads(json.dumps(summary))  # horizon keys become strings, as they are when read back
    out = ROOT / "evals"
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "RESULTS.md").write_text(markdown(summary), encoding="utf-8")
    web = ROOT / "apps" / "web" / "src" / "data" / "evaluation.json"
    web.write_text(json.dumps(for_web(summary), indent=2) + "\n", encoding="utf-8")
    print(f"done in {time.time() - started:.0f}s: evals/summary.json, evals/RESULTS.md, {web.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
