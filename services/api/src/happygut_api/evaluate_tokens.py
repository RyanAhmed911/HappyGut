"""Token use per feature: how many tokens a meal check and an Ask HappyGut question really cost, and what our design
choices save.

Runs real meal checks (typed meals from ``evals/sets/router_meals.json`` plus red-flag messages from
``evals/sets/redflag.json``) and the Ask HappyGut questions (``evals/sets/ask_questions.json``) in-process on the
simulated test accounts, with the configured models. Every model attempt reports its provider's token count
(router.note_usage), so the totals include weak answers, escalations and retries.

    cd services/api
    uv run --extra pii python -m happygut_api.evaluate_tokens      # 24 meals + all questions, ~10 minutes
    uv run python -m happygut_api.evaluate_tokens --meals 60 --no-ask

Needs GEMINI_API_KEY and GROQ_API_KEY. Writes ``evals/TOKENS.md`` and ``evals/tokens.json``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

from .demo import PERSONAS, seed_demo
from .main import build_services
from .settings import REPO_ROOT, get_settings

SETS = REPO_ROOT / "evals" / "sets"
SEEDS = REPO_ROOT / "data" / "seeds"
OUT_MD = REPO_ROOT / "evals" / "TOKENS.md"
OUT_JSON = REPO_ROOT / "evals" / "tokens.json"


def _route_tokens(route: dict | None) -> tuple[int, int, int]:
    """(input, output, model calls) over one router trace."""
    if not route:
        return 0, 0, 0
    calls = sum(1 for a in route.get("attempts", []) if a.get("outcome") in ("ok", "weak", "error"))
    return int(route.get("tokens_in", 0)), int(route.get("tokens_out", 0)), calls


def _sum(routes: list[dict | None]) -> dict:
    tin = tout = calls = 0
    for r in routes:
        a, b, c = _route_tokens(r)
        tin, tout, calls = tin + a, tout + b, calls + c
    return {"in": tin, "out": tout, "calls": calls}


def pick_meals(n: int) -> list[dict]:
    meals = json.loads((SETS / "router_meals.json").read_text(encoding="utf-8"))["meals"]
    en = [m for m in meals if m["lang"] == "en"]
    bn = [m for m in meals if m["lang"] == "bn"]
    half = n // 2
    return en[:n - half] + bn[:half]


def pick_red_flags(n: int = 4) -> list[dict]:
    pos = json.loads((SETS / "redflag.json").read_text(encoding="utf-8"))["positive"]
    out, seen = [], set()
    for p in pos:  # one per language first, then the rest
        if p["lang"] not in seen:
            out.append(p)
            seen.add(p["lang"])
    return (out + [p for p in pos if p not in out])[:n]


async def meal_rows(s, patient, meals: list[dict], kind: str, pause_s: float) -> list[dict]:
    rows = []
    for m in meals:
        lang = "bn" if m["lang"].startswith("bn") else "en"
        started = time.perf_counter()
        trace, outcome = None, "done"
        async for ev in s.flow.stream(patient, lang, m["text"], None):
            if ev.name == "explanation":
                trace = ev.data.get("trace")
            elif ev.name in ("red_flag", "error", "not_food"):
                outcome = ev.name
        ms = round((time.perf_counter() - started) * 1000)
        perception = (trace or {}).get("perception") or {}
        explanation = (trace or {}).get("explanation") or {}
        p = _sum([perception.get("route")])
        e = _sum(explanation.get("routes") or [])
        rows.append({
            "kind": kind, "lang": m["lang"], "text": m["text"], "outcome": outcome, "ms": ms,
            "perception": perception.get("method", "none"), "explanation": explanation.get("source", "none"),
            "guard_retries": explanation.get("guard_retries", 0),
            "tokens": {"perceive": p, "explain": e,
                       "total": {"in": p["in"] + e["in"], "out": p["out"] + e["out"], "calls": p["calls"] + e["calls"]}},
        })
        r = rows[-1]["tokens"]["total"]
        print(f"  meal [{m['lang']}] {outcome} {r['in']}+{r['out']} tokens, {r['calls']} calls, {ms} ms", flush=True)
        if r["calls"]:
            await asyncio.sleep(pause_s)  # Groq's free tier allows about 8,000 tokens a minute
    return rows


async def ask_rows(s, patients: dict, pause_s: float) -> list[dict]:
    rows = []
    for q in json.loads((SETS / "ask_questions.json").read_text(encoding="utf-8"))["questions"]:
        started = time.perf_counter()
        reply = await s.assistant.ask(patients[q["persona"]], q["q"], q["lang"])
        ms = round((time.perf_counter() - started) * 1000)
        steps = {st["step"]: st for st in reply["trace"]["steps"]}
        plan = _sum([steps.get("plan", {}).get("route")])
        answer = _sum(steps.get("answer", {}).get("routes") or [])
        rows.append({
            "kind": "safety" if q.get("safety") else "question", "lang": q["lang"], "text": q["q"], "ms": ms,
            "intent": reply["intent"], "plan": steps.get("plan", {}).get("method"), "source": reply["source"],
            "tokens": {"plan": plan, "answer": answer,
                       "total": {"in": plan["in"] + answer["in"], "out": plan["out"] + answer["out"],
                                 "calls": plan["calls"] + answer["calls"]}},
        })
        r = rows[-1]["tokens"]["total"]
        print(f"  ask {q['id']} {r['in']}+{r['out']} tokens, {r['calls']} calls, {ms} ms", flush=True)
        if r["calls"]:
            await asyncio.sleep(pause_s)
    return rows


def knowledge_tokens(settings) -> dict | None:
    """What a design without the engine would send: the model would need every dish and Rule Card in its context to
    decide a verdict. Counted with Gemini's own tokenizer (count_tokens, no generation), not run."""
    texts = [p.read_text(encoding="utf-8") for d in ("dishes", "rule_cards") for p in sorted((SEEDS / d).glob("*.yaml"))]
    try:
        from google.genai import Client
        from google.genai.types import HttpOptions

        from .model_catalog import GEMINI_API_VERSION

        client = Client(api_key=settings.gemini_api_key, http_options=HttpOptions(api_version=GEMINI_API_VERSION))
        model = "gemini-flash-lite-latest"  # the route's first model for typed meals (evals/ROUTER.md)
        n = client.models.count_tokens(model=model, contents="\n\n".join(texts)).total_tokens
        return {"tokens": int(n), "files": len(texts), "model": model}
    except Exception as exc:  # noqa: BLE001 - the report says it wasn't counted
        print(f"  (knowledge base not counted: {type(exc).__name__})", flush=True)
        return None


def stats(rows: list[dict], key: str = "total") -> dict:
    ins = [r["tokens"][key]["in"] for r in rows]
    outs = [r["tokens"][key]["out"] for r in rows]
    calls = [r["tokens"][key]["calls"] for r in rows]
    return {"n": len(rows), "median_in": statistics.median(ins) if ins else 0, "median_out": statistics.median(outs) if outs else 0,
            "mean_total": round(statistics.mean([a + b for a, b in zip(ins, outs)])) if ins else 0,
            "max_total": max([a + b for a, b in zip(ins, outs)], default=0),
            "no_model": sum(c == 0 for c in calls), "calls": sum(calls),
            "median_ms": statistics.median([r["ms"] for r in rows]) if rows else 0}


def summary(data: dict) -> dict:
    meals = [r for r in data["meals"] if r["kind"] == "meal"]
    flags = [r for r in data["meals"] if r["kind"] == "red_flag"]
    out = {"meals": stats(meals), "meals_en": stats([r for r in meals if r["lang"] == "en"]),
           "meals_bn": stats([r for r in meals if r["lang"] == "bn"]), "red_flags": stats(flags) if flags else None,
           "perception_skipped": sum(r["perception"] == "name_match" for r in meals),
           "explain_only": stats(meals, "explain"), "perceive_only": stats(
               [r for r in meals if r["perception"] == "model"], "perceive"),
           "guard_retries": sum(r["guard_retries"] > 0 for r in meals),
           "template": sum(r["explanation"] == "template" for r in meals)}
    if data.get("ask"):
        qs = [r for r in data["ask"] if r["kind"] == "question"]
        safety = [r for r in data["ask"] if r["kind"] == "safety"]
        out["ask"] = stats(qs)
        out["ask_plan_by_rules"] = sum(r["plan"] == "rules" for r in qs)
        out["ask_safety"] = stats(safety) if safety else None
    return out


def _k(n: float) -> str:
    return f"{n:,.0f}"


def markdown(data: dict, sm: dict) -> str:
    m, kb = sm["meals"], data.get("knowledge")
    lines = [
        "# Token use per feature", "",
        f"Run on {data['date']} by `uv run --extra pii python -m happygut_api.evaluate_tokens` on the simulated test accounts; "
        "every row in `tokens.json`. Token counts are the providers' own (input + output), summed over every model "
        "attempt, including weak answers and rewrites. A failed call that returned no usage counts as 0. "
        "Models: " + ", ".join(f"{k} → {v}" for k, v in data["models"].items()) + ".", "",
        "## What one use costs", "",
        "| Feature | Runs | Median tokens in | Median tokens out | Mean total | Most | No model call | Median time |",
        "|---|---|---|---|---|---|---|---|",
    ]

    def row(name: str, st: dict | None) -> None:
        if st:
            lines.append(f"| {name} | {st['n']} | {_k(st['median_in'])} | {_k(st['median_out'])} | {_k(st['mean_total'])} | "
                         f"{_k(st['max_total'])} | {st['no_model']} of {st['n']} | {st['median_ms'] / 1000:.1f} s |")

    row("Meal check, typed (all)", m)
    row("… English", sm["meals_en"])
    row("… Bangla", sm["meals_bn"])
    row("… reading the meal (only when a model read it)", sm["perceive_only"])
    row("… writing the explanation", sm["explain_only"])
    row("Meal check with a danger sign", sm["red_flags"])
    row("Ask HappyGut question", sm.get("ask"))
    row("Ask HappyGut, medicine or danger sign", sm.get("ask_safety"))
    lines += ["", "## Where the design saves tokens", "",
              "| Choice | What happened in this run |", "|---|---|",
              f"| The engine decides the verdict, so no model reasons over the knowledge base | "
              + (f"Our 109 dishes and 25 Rule Cards are {_k(kb['tokens'])} tokens ({kb['model']} tokenizer, counted, not run). "
                 f"A model asked to decide would need them in every check; our median check sends {_k(m['median_in'])} |"
                 if kb else "Not counted in this run |"),
              f"| Typed dish names are matched locally first | {sm['perception_skipped']} of {m['n']} typed meals needed no model to read them |",
              f"| Danger signs stop before any model | {sm['red_flags']['no_model'] if sm['red_flags'] else 0} of "
              f"{sm['red_flags']['n'] if sm['red_flags'] else 0} red-flag messages used 0 tokens |",
              f"| Small model first; a stronger one only when an answer fails a check | {sm['guard_retries']} of {m['n']} "
              f"explanations were rewritten after the guard; {sm['template']} fell back to the template |",
              "| Paper search runs locally; the app's question embeddings are computed offline | 0 embedding calls per meal check |"]
    if sm.get("ask"):
        lines.append(f"| Ask HappyGut: medicine and danger-sign questions are answered by rules | "
                     f"{sm['ask_safety']['no_model'] if sm.get('ask_safety') else 0} of "
                     f"{sm['ask_safety']['n'] if sm.get('ask_safety') else 0} used 0 tokens; "
                     f"{sm['ask_plan_by_rules']} of {sm['ask']['n']} questions were routed by rules when no model answered |")
    lines += ["", "## Limits", "",
              "- Typed meals written by the coding agent (the router benchmark set), not from users; no photos in this run.",
              "- Free-tier limits shape the numbers: when a model is out of quota, the router moves on, so a run on another "
              "day can pick different models.",
              "- The knowledge-base comparison counts tokens; it doesn't claim a model could decide verdicts well from them.", ""]
    return "\n".join(lines)


async def run(n_meals: int, ask: bool, pause_s: float) -> dict:
    settings = get_settings()
    s = build_services(settings)
    await seed_demo(s.store, s.knowledge, s.insights, s.flow)
    patients = {p.key: next(x for x in s.store.patients.values() if x.id == p.patient_id) for p in PERSONAS}
    nusrat = patients["nusrat"]
    print("meal checks", flush=True)
    rows = await meal_rows(s, nusrat, pick_meals(n_meals), "meal", pause_s)
    rows += await meal_rows(s, nusrat, pick_red_flags(), "red_flag", pause_s)
    ask_out = None
    if ask and s.assistant is not None:
        print("Ask HappyGut", flush=True)
        ask_out = await ask_rows(s, patients, pause_s)
    return {"date": time.strftime("%Y-%m-%d"),
            "models": {k: v["first"] for k, v in (s.router.describe() if s.router else {}).items()},
            "knowledge": knowledge_tokens(settings), "meals": rows, "ask": ask_out}


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--meals", type=int, default=24, help="typed meals, half English and half Bangla (max 60)")
    ap.add_argument("--no-ask", action="store_true", help="skip the Ask HappyGut questions")
    ap.add_argument("--report-only", action="store_true", help="recount the knowledge base and rewrite the report from tokens.json")
    ap.add_argument("--pause", type=float, default=6.0, help="seconds to wait after a model call (free-tier limits)")
    args = ap.parse_args(argv)
    if args.report_only:
        data = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        data["knowledge"] = knowledge_tokens(get_settings())
    else:
        data = asyncio.run(run(args.meals, not args.no_ask, args.pause))
    sm = summary(data)
    data["summary"] = sm
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    OUT_MD.write_text(markdown(data, sm), encoding="utf-8")
    print(json.dumps(sm, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
