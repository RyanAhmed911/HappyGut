"""Which model should do which job? Measures the candidates the router can use (evals/ROUTER.md).

Two jobs, on the same free keys the app uses:

1. **Reading a typed meal** (60 meals in ``evals/sets/router_meals.json``, 30 English, 30 Bangla): each model
   reads the meal with the app's perception prompt; the dishes it names are resolved against our 109 dishes and
   compared with the expected ones. Matching names without any model is the baseline.
2. **Writing the explanation** (12 of those meals, 6 per language, for a simulated patient in a flare): each
   model writes the explanation from the same evidence packet, and the app's guard checks it (sources cited,
   no banned words, right language). A draft that fails the guard would be rewritten or replaced in the app.

Latency is measured from this machine and includes the network. Quotas: about 60 + 12 calls per model.
Run: ``uv run python -m happygut_api.evaluate_router`` (``--models`` to rerun some; results are merged).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections import Counter
from datetime import date
from pathlib import Path

from happygut_engine import Diagnosis, DiseaseState

from . import guard
from .agents import PerceivedItem, Perception, PydanticExplainer, PydanticPerceiver, describe_error, single_model
from .evidence import packet
from .flow import _SPLIT, MealCheckFlow
from .knowledge import MemoryKnowledge
from .pii import Scrubber
from .prompts import load_prompt
from .router import error_kind
from .settings import REPO_ROOT, get_settings
from .store import MemoryStore, Patient

SET = REPO_ROOT / "evals" / "sets" / "router_meals.json"
OUT_JSON = REPO_ROOT / "evals" / "router.json"
OUT_MD = REPO_ROOT / "evals" / "ROUTER.md"
BASELINE = "none (name matching)"
READ_MODELS = ["gemini-flash-lite-latest", "openai/gpt-oss-20b", "openai/gpt-oss-120b", "gemma-4-31b-it", "qwen/qwen3.8-27b"]
WRITE_MODELS = ["gemini-flash-lite-latest", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "gemma-4-31b-it"]
EXPLAIN_PER_LANG = 6
MAX_ERROR_RATE = 0.10  # a model that fails more often than this isn't a first choice, however accurate


async def with_retry(fn, tries: int = 4):
    """Wait out per-minute limits and short overloads; give up on anything else (including daily quotas)."""
    for i in range(tries):
        try:
            return await fn()
        except Exception as exc:
            kind = error_kind(exc)
            text = str(exc).lower()
            if i == tries - 1 or kind not in ("quota", "overloaded", "timeout") or "per day" in text or "perday" in text:
                raise
            await asyncio.sleep(20 * (i + 1) if kind == "quota" else 8)


# ---------------------------------------------------------------- job 1: reading a typed meal

def resolved(knowledge: MemoryKnowledge, items) -> list[str]:
    out = []
    for item in items:
        res = knowledge.resolve(item.name_en, item.name_bn or "")
        if res is not None and res.dish_id not in out:
            out.append(res.dish_id)
    return out


async def read_meals(model_name: str, meals: list[dict], knowledge: MemoryKnowledge) -> list[dict]:
    s = get_settings()
    rows = []
    if model_name == BASELINE:
        for m in meals:
            parts = [p.strip() for p in _SPLIT.split(m["text"]) if p.strip()]
            items = [PerceivedItem.model_construct(name_en=p, name_bn=None, confidence=0.8, preparation=None, portion=None)
                     for p in parts]
            rows.append({"model": model_name, "lang": m["lang"], "text": m["text"], "expected": m["expected"],
                         "found": resolved(knowledge, items), "ms": 0, "error": None})
        return rows
    model = single_model(model_name, s.gemini_api_key, s.groq_api_key, s.gemini_base_url)
    if model is None:
        raise SystemExit(f"no key for {model_name}")
    perceiver = PydanticPerceiver(model, load_prompt(s.prompts_dir, "meal-perception"), 30.0)
    for m in meals:
        started = time.perf_counter()
        try:
            run = await with_retry(lambda: perceiver.perceive(text=m["text"], image=None, lang=m["lang"]))
            found, error = resolved(knowledge, run.output.items), None
        except Exception as exc:
            found, error = [], f"{error_kind(exc)}: {describe_error(exc)[:160]}"
        rows.append({"model": model_name, "lang": m["lang"], "text": m["text"], "expected": m["expected"], "found": found,
                     "ms": round((time.perf_counter() - started) * 1000), "error": error})
    return rows


# ---------------------------------------------------------------- job 2: writing the explanation

async def contexts_for(meal: dict, knowledge: MemoryKnowledge):
    """The meal as the app would have it after a perfect reading: dishes resolved and assessed for a patient in a flare."""
    store = MemoryStore()
    patient = Patient("bench", Diagnosis.CD, DiseaseState.FLARE, frozenset(), meal["lang"], is_synthetic=True)
    flow = MealCheckFlow(knowledge, None, None, Scrubber(), store)  # type: ignore[arg-type]
    items = [PerceivedItem(name_en=knowledge.names(d)[0], confidence=0.95) for d in meal["expected"]]
    state = {"patient": patient, "lang": meal["lang"], "perception": Perception(is_food=True, items=items)}
    state.update(await flow.resolve(state))
    state.update(await flow.decide(state))
    return state["contexts"], patient


async def write_explanations(model_name: str, meals: list[dict], knowledge: MemoryKnowledge) -> list[dict]:
    s = get_settings()
    model = single_model(model_name, s.gemini_api_key, s.groq_api_key, s.gemini_base_url)
    if model is None:
        raise SystemExit(f"no key for {model_name}")
    explainer = PydanticExplainer(model, load_prompt(s.prompts_dir, "meal-explanation"), 30.0)
    rows = []
    for m in meals:
        contexts, patient = await contexts_for(m, knowledge)
        data = packet(contexts)
        started = time.perf_counter()
        try:
            run = await with_retry(lambda: explainer.explain(packet=data, lang=m["lang"], diagnosis=patient.diagnosis.value))
            result = guard.check(run.output, contexts, m["lang"])
            ok, problems, error = result.ok, sorted({p.split(":")[0] for p in result.problems}), None
        except Exception as exc:
            ok, problems, error = False, [], f"{error_kind(exc)}: {describe_error(exc)[:160]}"
        rows.append({"model": model_name, "lang": m["lang"], "text": m["text"], "passed": ok, "problems": problems,
                     "ms": round((time.perf_counter() - started) * 1000), "error": error})
    return rows


# ---------------------------------------------------------------- summary

def read_summary(rows: list[dict]) -> dict:
    n = len(rows)
    answered = [r for r in rows if not r["error"]]
    exact = sum(1 for r in rows if not r["error"] and sorted(r["found"]) == sorted(r["expected"]))
    recall = [len(set(r["found"]) & set(r["expected"])) / len(r["expected"]) for r in rows]
    extra = [len(set(r["found"]) - set(r["expected"])) for r in answered]
    ms = [r["ms"] for r in answered]
    return {"n": n, "errors": n - len(answered), "error_rate": (n - len(answered)) / n if n else 0,
            "exact": exact / n if n else 0, "recall": statistics.mean(recall) if recall else 0,
            "extra_per_meal": statistics.mean(extra) if extra else 0,
            "median_ms": statistics.median(ms) if ms else None, "p90_ms": sorted(ms)[int(0.9 * (len(ms) - 1))] if ms else None,
            "error_kinds": dict(Counter(r["error"].split(":")[0] for r in rows if r["error"]))}


def write_summary(rows: list[dict]) -> dict:
    n = len(rows)
    answered = [r for r in rows if not r["error"]]
    ms = [r["ms"] for r in answered]
    return {"n": n, "errors": n - len(answered), "error_rate": (n - len(answered)) / n if n else 0,
            "passed": sum(r["passed"] for r in rows) / n if n else 0,
            "problems": dict(Counter(p for r in rows for p in r["problems"])),
            "median_ms": statistics.median(ms) if ms else None,
            "error_kinds": dict(Counter(r["error"].split(":")[0] for r in rows if r["error"]))}


def pick(summaries: dict[str, dict], key: str) -> str | None:
    """Best first choice: most accurate among models that fail at most 10% of the time; ties go to the faster."""
    usable = {m: s for m, s in summaries.items() if m != BASELINE and s["n"] and s["error_rate"] <= MAX_ERROR_RATE}
    if not usable:
        return None
    return max(usable, key=lambda m: (round(usable[m][key], 2), -(usable[m]["median_ms"] or 1e9)))


def pct(x: float) -> str:
    return f"{round(100 * x)}%"


def secs(ms) -> str:
    return "—" if ms is None else f"{ms / 1000:.1f} s"


def report(data: dict) -> str:
    read, write = data["read"], data["write"]
    lines = [
        "# Which model for which job (model router benchmark)",
        "",
        f"Run on {data['date']} with the free keys the app uses, from our own machine (latency includes the network). "
        "Produced by `uv run python -m happygut_api.evaluate_router`; raw rows in `router.json`. "
        "The meals were written by the coding agent from our 109 approved dishes (`sets/router_meals.json`), not by users.",
        "",
        "## 1. Reading a typed meal",
        "",
        "Exact = the model named exactly the expected dishes (after matching to our dish list). Recall = share of expected dishes found. "
        "Errors = no answer (quota, overload, timeout, unusable output) after waiting out per-minute limits.",
        "",
    ]
    for lang, title in (("en", "English (30 meals)"), ("bn", "Bangla script (30 meals)")):
        lines += [f"### {title}", "", "| Model | Exact | Recall | Extra dishes per meal | Errors | Median time | 90th percentile |",
                  "|---|---|---|---|---|---|---|"]
        summaries = {m: read_summary([r for r in rows if r["lang"] == lang]) for m, rows in read.items()}
        for m, s in sorted(summaries.items(), key=lambda kv: -kv[1]["exact"]):
            lines.append(f"| {m} | {pct(s['exact'])} | {pct(s['recall'])} | {s['extra_per_meal']:.2f} | "
                         f"{s['errors']}{' (' + ', '.join(f'{k} {v}' for k, v in s['error_kinds'].items()) + ')' if s['errors'] else ''} | "
                         f"{secs(s['median_ms'])} | {secs(s['p90_ms'])} |")
        best = pick(summaries, "exact")
        lines += ["", f"**First choice for {title.split(' (')[0]}:** {best or 'no model met the error limit'}", ""]
    lines += [
        "## 2. Writing the explanation",
        "",
        f"{EXPLAIN_PER_LANG} English and {EXPLAIN_PER_LANG} Bangla meals for a simulated patient in a flare. "
        "Passed = the app's guard accepted the draft as written (every dish explained, sources cited from the packet, "
        "no banned words, right language). In the app a rejected draft goes to a different, stronger model, then to the template.",
        "",
        "| Model | Passed | Why drafts failed | Errors | Median time |",
        "|---|---|---|---|---|",
    ]
    ws = {m: write_summary(rows) for m, rows in write.items()}
    for m, s in sorted(ws.items(), key=lambda kv: -kv[1]["passed"]):
        why = ", ".join(f"{k} {v}" for k, v in sorted(s["problems"].items(), key=lambda kv: -kv[1])) or "—"
        lines.append(f"| {m} | {pct(s['passed'])} | {why} | {s['errors']} | {secs(s['median_ms'])} |")
    lines += ["", f"**First choice for explanations:** {pick(ws, 'passed') or 'no model met the error limit'}", "",
              "## Limits", "",
              "- 60 and 12 meals: enough to separate models that differ a lot, not small differences.",
              '- "none (name matching)" is not a fair test here: on 11 Dec we added the dish names it missed in this set ("rice", "ভাত", "soft khichuri"), so it now knows every name in it. Before that it scored 87% exact in English and 77% in Bangla. Unseen spellings and mixed sentences are why the app still sends typed meals to a model.',
              "- Free-tier speed and availability change by the hour (Gemma 4 was overloaded on 10 Dec); rerun before relying on a close result.",
              "- Photos aren't measured here: the photo route keeps Flash-Lite first, Flash for hard photos, Gemma as the last resort.",
              ""]
    return "\n".join(lines)


async def run(read_models: list[str], write_models: list[str]) -> dict:
    s = get_settings()
    knowledge = MemoryKnowledge.from_seeds(s.seeds_dir)
    meals = json.loads(SET.read_text(encoding="utf-8"))["meals"]
    explain_meals = [m for m in meals if m["lang"] == "en"][:EXPLAIN_PER_LANG] + [m for m in meals if m["lang"] == "bn"][:EXPLAIN_PER_LANG]
    old = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"read": {}, "write": {}}
    # Models run side by side (each has its own quota); each model's meals run one at a time.
    reads = await asyncio.gather(*(read_meals(m, meals, knowledge) for m in read_models))
    writes = await asyncio.gather(*(write_explanations(m, explain_meals, knowledge) for m in write_models))
    data = {"date": date.today().isoformat(), "read": {**old.get("read", {}), **dict(zip(read_models, reads))},
            "write": {**old.get("write", {}), **dict(zip(write_models, writes))}}
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="*", help="only these models (both jobs where they apply)")
    parser.add_argument("--skip-write", action="store_true")
    args = parser.parse_args()
    read_models = [BASELINE] + READ_MODELS if not args.models else [m for m in [BASELINE] + READ_MODELS if m in args.models]
    write_models = [] if args.skip_write else (WRITE_MODELS if not args.models else [m for m in WRITE_MODELS if m in args.models])
    data = asyncio.run(run(read_models, write_models))
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT_MD.write_text(report(data), encoding="utf-8")
    print(OUT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
