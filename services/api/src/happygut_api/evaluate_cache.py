"""How often would the explanation cache be reused? A replay of simulated patients through the real decision step.

For each simulated patient (the same cohort as ``evaluate``), every logged day in order: the Pattern Finder is refit
on the diary so far (as the app does before each meal check, after 14 days), and the meals of that day go through
the meal check's own decision step (``MealCheckFlow.decide``: engine verdict, evidence, paper quote). The evidence
packet that would go to the explanation model gives the cache key (``explain_cache.cache_key``). All patients share
one cache, as on the server, with a simulated clock. No model is called: a miss counts as one explanation call, and
the cache stores it as if it passed the guard (29 of 30 did on the first try, ``evals/TOKENS.md``).

Two usage patterns, because nobody checks every meal: **every meal** (each logged meal checked) and **one a day**
(one meal per day, picked at random). Tokens saved use the median explanation call in ``evals/tokens.json``.

    uv run python -m happygut_api.evaluate_cache                 # 24 patients x 120 days, about 8 minutes on 4 cores
    uv run python -m happygut_api.evaluate_cache --patients 10

Writes ``evals/CACHE.md`` and ``evals/cache.json``. Every patient is simulated.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from happygut_engine import Diagnosis, DiseaseState, find_patterns
from happygut_engine.patterns import personal_evidence
from happygut_engine.simulate import simulate

from .demo import build_menu
from .evaluate import food_candidates, patient_config, records
from .evidence import packet
from .explain_cache import ExplanationCache, cache_key
from .flow import MealCheckFlow, _Pending
from .insights import MIN_DAYS_FOR_PATTERNS, PATTERN_CONFIG
from .knowledge import MemoryKnowledge
from .main import load_passages
from .pii import Scrubber
from .prompts import load_prompt
from .settings import REPO_ROOT, get_settings
from .store import MemoryStore, Patient

EVALS = REPO_ROOT / "evals"
DAYS = 120
SLOT_HOUR = {"breakfast": 8, "lunch": 13, "snack": 17, "dinner": 21}


def _median_explain_tokens() -> int:
    t = json.loads((EVALS / "tokens.json").read_text(encoding="utf-8"))
    e = t["summary"]["explain_only"]
    return int(e["median_in"] + e["median_out"])


_W: dict = {}  # per worker process: knowledge, menu, flow, prompt


def _init() -> None:
    s = get_settings()
    knowledge = MemoryKnowledge.from_seeds(s.seeds_dir)
    menu = build_menu(knowledge)
    _W.update(knowledge=knowledge, menu=menu, by_name={m.name: m for m in menu}, candidates=food_candidates(menu),
              prompt=load_prompt(s.prompts_dir, "meal-explanation").ref,
              flow=MealCheckFlow(knowledge, None, None, Scrubber(), MemoryStore(), passages=load_passages(s)))  # type: ignore[arg-type]


def patient_rows(i: int) -> tuple[int, list[tuple[float, str, str, bool, str]]]:
    """(meal checks, rows) for simulated patient ``i``; a row is (time, key, patient, has personal evidence, meal slot)."""
    if not _W:
        _init()
    return asyncio.run(_patient_rows(i))


async def _patient_rows(i: int) -> tuple[int, list]:
    knowledge, flow, by_name = _W["knowledge"], _W["flow"], _W["by_name"]
    config, _ = patient_config(i, _W["candidates"])
    sim = simulate(config, _W["menu"])
    dx = Diagnosis.CD if i % 2 == 0 else Diagnosis.UC
    lang = "bn" if i % 3 else "en"  # two in three patients use Bangla
    checks, rows = 0, []
    for day in sim:
        if not day.logged or not day.foods:
            continue
        past = [x for x in sim if x.offset < day.offset]
        recs = records(past, by_name, replace(config, days=day.offset)) if past else []
        personal = personal_evidence(find_patterns(recs, config=PATTERN_CONFIG), PATTERN_CONFIG) \
            if len(recs) >= MIN_DAYS_FOR_PATTERNS else {}
        state = DiseaseState.FLARE if any(a <= day.offset <= b for a, b in config.flare_windows) else DiseaseState.REMISSION
        patient = Patient(f"sim-{i}", dx, state, frozenset(), lang, is_synthetic=True)
        flow.personal = lambda _p, ev=personal: _const(ev)
        meals: dict[str, list[str]] = defaultdict(list)
        for f in day.foods:
            meals[f.time_of_day].append(f.name)
        for slot, names in meals.items():
            pending = []
            for dish_id in names:
                en, bn = knowledge.names(dish_id)
                pending.append(_Pending(en, bn if lang == "bn" else en, knowledge.evidence(dish_id, 0.9, 1.0), resolved=True))
            out = await flow.decide({"patient": patient, "lang": lang, "pending": pending})
            checks += 1
            if not any(c.explainable for c in out["contexts"]):
                continue  # no model call for this meal anyway
            key = cache_key(_W["prompt"], lang, dx.value, packet(out["contexts"]))
            rows.append(((day.offset * 24 + SLOT_HOUR.get(slot, 12)) * 3600.0, key, f"sim-{i}", bool(personal), slot))
    return checks, rows


def replay(patients: int, workers: int = 4, seed: int = 7) -> dict:
    with ProcessPoolExecutor(max_workers=workers, initializer=_init) as pool:
        per_patient = list(pool.map(patient_rows, range(patients)))
    rng = random.Random(seed)
    requests: dict[str, list] = {"every meal": [], "one a day": []}
    for _, rows in per_patient:
        requests["every meal"] += rows
        by_day: dict[int, list] = defaultdict(list)
        for r in rows:
            by_day[int(r[0] // 86400)].append(r)
        requests["one a day"] += [rng.choice(v) for _, v in sorted(by_day.items())]
    tokens = _median_explain_tokens()
    s = get_settings()
    result: dict = {"date": time.strftime("%Y-%m-%d"), "patients": patients, "days": DAYS,
                    "prompt": load_prompt(s.prompts_dir, "meal-explanation").ref,
                    "meal_checks": sum(c for c, _ in per_patient), "explained": len(requests["every meal"]),
                    "tokens_per_call": tokens, "scenarios": {}}
    for name, rows in requests.items():
        rows.sort()
        with_personal = [r for r in rows if r[3]]
        result["scenarios"][name] = {
            "requests": len(rows), "shared": _run(rows, shared=True, tokens=tokens),
            "own_only": _run(rows, shared=False, tokens=tokens),
            "share_with_personal_evidence": round(len(with_personal) / len(rows), 3) if rows else None,
            "hit_rate_with_personal": _run(rows, shared=True, tokens=tokens, only_personal=True)["hit_rate"],
            "hit_rate_without_personal": _run(rows, shared=True, tokens=tokens, only_personal=False)["hit_rate"],
        }
    return result


async def _const(value):
    return value


def _run(rows: list, shared: bool, tokens: int, only_personal: bool | None = None) -> dict:
    now = [0.0]
    caches: dict[str, ExplanationCache] = {}
    hits = asked = 0
    for t, key, who, has_personal, _slot in rows:
        now[0] = t
        cache = caches.setdefault("all" if shared else who, ExplanationCache(clock=lambda: now[0]))
        hit = cache.get(key) is not None
        if not hit:
            cache.put(key, None, "model", "", tokens)  # type: ignore[arg-type]
        if only_personal is None or only_personal == has_personal:
            asked += 1
            hits += hit
    return {"hit_rate": round(hits / asked, 3) if asked else None, "hits": hits, "calls": asked - hits,
            "tokens_saved": hits * tokens}


def markdown(r: dict) -> str:
    lines = [
        "# Explanation cache: how often is an explanation reused?", "",
        f"Run on {r['date']} by `uv run python -m happygut_api.evaluate_cache`; raw numbers in `cache.json`. "
        f"**All {r['patients']} patients are simulated** (the cohort of `RESULTS.md`, {r['days']} days each; even-numbered "
        "patients have Crohn's disease, odd ones ulcerative colitis; two in three use Bangla). No model was called.", "",
        f"Each logged meal went through the meal check's real decision step with the person's patterns refit on their diary "
        f"so far, giving {r['meal_checks']:,} meal checks"
        + (" (every simulated dish is in the knowledge base, so each would ask the model for an explanation)"
           if r["explained"] == r["meal_checks"] else
           f", of which {r['explained']:,} would ask the model for an explanation (the rest are Not sure)")
        + ". The cache key is the exact evidence the model would get "
        f"(`explain_cache.py`, prompt {r['prompt']}): the dishes, rules, paper quote, and this person's pattern counts. "
        "All patients share one cache, as on the server: 1,000 entries, kept 7 days.", "",
        "| How people use it | Explanations asked for | Reused from the cache (shared) | Reused if each person had their own cache | "
        "Reuse when personal patterns are in the evidence | Reuse when they aren't | Model tokens saved |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, sc in r["scenarios"].items():
        sh, own = sc["shared"], sc["own_only"]
        pct = lambda x: "–" if x is None else f"{x:.0%}"
        lines.append(f"| {name} | {sc['requests']:,} | {pct(sh['hit_rate'])} ({sh['hits']:,}) | {pct(own['hit_rate'])} | "
                     f"{pct(sc['hit_rate_with_personal'])} | {pct(sc['hit_rate_without_personal'])} | "
                     f"≈ {sh['tokens_saved']:,} (at {r['tokens_per_call']:,} a call) |")
    lines += [
        "", "## What this means", "",
        "- Reuse happens when the evidence is exactly the same: the same dishes, disease state and language, and no change "
        "in the person's pattern counts since the last time. A new diary entry that changes a count makes a new key, so an "
        "explanation is never reused once the evidence behind it has moved.",
        "- A shared cache helps most before a person has patterns (the first 14 days, or no linked food): their evidence "
        "is then the same as anyone else's with the same diagnosis and state.",
        "- Only explanations the output guard accepted are kept, and a cached one is checked by the guard again before it "
        "is shown. The cache is in memory only, holds no name or typed text, and is emptied when the server restarts.", "",
        "## Limits", "",
        "- Simulated people eat from the app's dish list with simulated habits; real menus repeat differently.",
        "- Real users check some meals, not all; the two rows bracket that. A small free-tier server restarts when idle, "
        "which empties the cache, so real reuse can be lower.",
        "- Tokens saved assume every miss costs the median explanation call and that the first answer passes the guard.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--patients", type=int, default=24)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--skip-write", action="store_true")
    args = parser.parse_args(argv)
    r = replay(args.patients, args.workers)
    print(json.dumps(r["scenarios"], indent=1))
    if not args.skip_write:
        (EVALS / "cache.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (EVALS / "CACHE.md").write_text(markdown(r), encoding="utf-8")


if __name__ == "__main__":
    main()
