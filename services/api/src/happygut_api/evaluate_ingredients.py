"""How good are the estimates for dishes we have no recipe for? (evals/INGREDIENTS.md)

The test: pretend each of our reviewed dishes is unknown. A model gets only its English name and lists the usual
ingredients (the app's ``dish-ingredients`` prompt); the engine estimates the dish from that list, unconfirmed;
the verdict is compared with the one from the reviewed recipe, for six patient profiles. In the app the person
also corrects the list first, so this measures the model's list on its own.

What matters most is the dangerous direction: a dish that is a likely trigger shown as "Likely OK".

Run: ``uv run python -m happygut_api.evaluate_ingredients`` (11 calls per model: about 20 s on Gemini,
     about 5 minutes on each Groq model because of its free per-minute limit; use ``--models`` to run one).
     ``--rescore`` scores the saved ingredient lists again after a change to the table or the engine (no calls).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import date

from happygut_engine import DEFAULT_CONFIG, DishEvidence, Verdict, assess_meal

from . import estimates
from .agents import describe_error, single_model
from .evaluate import PROFILES
from .evaluate_router import with_retry
from .knowledge import MemoryKnowledge
from .prompts import load_prompt
from .router import INGREDIENTS, Route, Router
from .settings import REPO_ROOT, get_settings

OUT_JSON = REPO_ROOT / "evals" / "ingredients.json"
OUT_MD = REPO_ROOT / "evals" / "INGREDIENTS.md"
MODELS = ["gemini-flash-lite-latest", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
BATCH = 10
AT_ONCE = {"gemini-flash-lite-latest": 4}  # Groq's free tier allows 8,000 tokens a minute: one call at a time, with waits


async def ask(model_name: str, names: list[str], knowledge: MemoryKnowledge) -> dict:
    """The model's ingredient lists by dish name, with failures counted and never filled in."""
    s = get_settings()
    model = single_model(model_name, s.gemini_api_key, s.groq_api_key, s.gemini_base_url)
    if model is None:
        raise SystemExit(f"no key for {model_name}")
    prompt = load_prompt(s.prompts_dir, "dish-ingredients")
    gate = asyncio.Semaphore(AT_ONCE.get(model_name, 1))
    lists: dict[str, dict] = {}
    errors: list[str] = []
    times: list[int] = []

    async def one(batch: list[str]) -> None:
        async def call():
            router = Router({INGREDIENTS: Route(model_name)}, {model_name: model})  # fresh: no cooling between retries
            breaker = estimates.RoutedBreakdown(router, prompt, knowledge.ingredients, 30.0)
            try:
                return await breaker.breakdown(batch)
            except Exception as exc:
                raise (exc.errors[-1] if getattr(exc, "errors", None) else exc) from None
        async with gate:
            started = time.perf_counter()
            try:
                out, *_ = await with_retry(call, tries=3)
            except Exception as exc:
                errors.append(describe_error(exc)[:160])
                return
            times.append(round((time.perf_counter() - started) * 1000))
        by_number = {d.number: d for d in out.dishes}
        for i, name in enumerate(batch, start=1):
            if i in by_number:
                lists[name] = estimates.proposal(knowledge.ingredients, by_number[i])

    await asyncio.gather(*(one(names[i:i + BATCH]) for i in range(0, len(names), BATCH)))
    return {"model": model_name, "prompt": prompt.ref, "lists": lists, "errors": errors,
            "ms_per_call": sorted(times)[len(times) // 2] if times else None}


def score(lists: dict[str, dict], knowledge: MemoryKnowledge) -> dict:
    rules = knowledge.rules()
    table = knowledge.ingredients
    order = {Verdict.LIKELY_OK: 0, Verdict.NOT_SURE: 0, Verdict.CAUTION: 1, Verdict.LIKELY_TRIGGER: 2}

    def verdict(dish: DishEvidence, profile) -> Verdict:
        return assess_meal([dish], profile, rules, {}, {}, DEFAULT_CONFIG).dishes[0].verdict

    out = {"dishes": 0, "no_list": [], "with_unknown_ingredient": 0, "assessments": 0, "same": 0, "stricter": 0, "milder": 0,
           "not_sure": 0, "triggers": 0, "trigger_shown_as_ok": []}
    for dish in knowledge.graph.dishes.values():
        estimate = lists.get(dish.name_en)
        if not estimate or not estimate["ingredients"]:
            out["no_list"].append(dish.id)
            continue
        out["dishes"] += 1
        out["with_unknown_ingredient"] += any(i["id"] is None for i in estimate["ingredients"])
        guess = estimates.evidence(table, estimate, 0)
        for key, profile in PROFILES.items():
            truth, got = verdict(dish.to_evidence(), profile), verdict(guess, profile)
            out["assessments"] += 1
            out["triggers"] += truth == Verdict.LIKELY_TRIGGER
            if got == Verdict.NOT_SURE:
                out["not_sure"] += 1
            elif got == truth:
                out["same"] += 1
            elif order[got] > order[truth]:
                out["stricter"] += 1
            else:
                out["milder"] += 1
                if truth == Verdict.LIKELY_TRIGGER and got == Verdict.LIKELY_OK:
                    out["trigger_shown_as_ok"].append(f"{dish.id} / {key}")
    return out


def markdown(data: dict) -> str:
    def pct(n: int, d: int) -> str:
        return f"{100 * n / d:.0f}%" if d else "n/a"

    lines = [
        "# Estimates for dishes we have no recipe for", "",
        f"Run on {data['date']} with `uv run python -m happygut_api.evaluate_ingredients`. Prompt: `{data['prompt']}`.", "",
        "**The test.** Each of our reviewed dishes is treated as unknown. A model sees only its English name and lists the "
        "usual ingredients. The rules engine estimates the dish from that list, and the verdict is compared with the one from "
        f"our reviewed recipe, for {len(PROFILES)} patient profiles. In the app the person corrects the list first; here nobody does, "
        "so this is the harder case.", "",
        "| Model | Dishes with a list | Same verdict | Stricter | Milder | Not sure | Likely trigger shown as Likely OK | Time per call (10 dishes) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in data["results"]:
        s = r["score"]
        n = s["assessments"]
        lines.append(f"| {r['model']} | {s['dishes']} of {s['dishes'] + len(s['no_list'])} | {pct(s['same'], n)} | {pct(s['stricter'], n)} | "
                     f"{pct(s['milder'], n)} | {pct(s['not_sure'], n)} | **{len(s['trigger_shown_as_ok'])} of {s['triggers']}** | "
                     f"{(r['ms_per_call'] or 0) / 1000:.1f} s |")
    lines += ["", "**Likely trigger shown as Likely OK**, by model:", ""]
    for r in data["results"]:
        missed = r["score"]["trigger_shown_as_ok"]
        lines.append(f"- {r['model']}: {', '.join(f'`{m}`' for m in missed) or 'none'}")
    lines += [
        "", "**Why estimates are stricter.** An estimated dish is rated \"Likely OK\" only if it would still not be a likely trigger "
        "with its medium levels one step higher (`engine/src/happygut_engine/verdict.py`, `_margin`). Recipes vary, so the "
        "engine is cautious on purpose.", "",
        "**Limits.** The reviewed levels are themselves typical-recipe estimates approved by an LLM judge, not measurements. "
        "These dishes are mostly Bangladeshi; foods from elsewhere aren't scored because we have no reviewed answer for them.", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="*", default=MODELS)
    ap.add_argument("--rescore", action="store_true")
    args = ap.parse_args()
    knowledge = MemoryKnowledge.from_seeds(get_settings().seeds_dir)
    names = [d.name_en for d in knowledge.graph.dishes.values()]
    async def run() -> list[dict]:
        return list(await asyncio.gather(*(ask(m, names, knowledge) for m in args.models)))

    fresh = [] if args.rescore else asyncio.run(run())
    old = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"results": []}  # read last: runs may overlap
    results = {r["model"]: r for r in [*old["results"], *fresh]}
    for r in results.values():
        r["score"] = score(r["lists"], knowledge)
    data = {"date": old["date"] if args.rescore else date.today().isoformat(), "prompt": load_prompt(get_settings().prompts_dir, "dish-ingredients").ref,
            "note": "Lists written by the models from dish names only; the dishes and profiles are ours, no patient data.",
            "results": sorted(results.values(), key=lambda r: MODELS.index(r["model"]) if r["model"] in MODELS else 99)}
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    OUT_MD.write_text(markdown(data), encoding="utf-8", newline="\n")
    print(markdown(data))
    for r in fresh:
        if r["errors"]:
            print(r["model"], "errors:", r["errors"])


if __name__ == "__main__":
    main()
