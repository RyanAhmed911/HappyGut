"""Token use per feature: how many tokens a meal check and an Ask HappyGut question really cost, and what our design
choices save.

Runs real meal checks (typed meals from ``evals/sets/router_meals.json`` plus red-flag messages from
``evals/sets/redflag.json``) and the Ask HappyGut questions (``evals/sets/ask_questions.json``) in-process on the
simulated test accounts, with the configured models. Every model attempt reports its provider's token count
(router.note_usage), so the totals include weak answers, escalations and retries.

    cd services/api
    uv run --extra pii python -m happygut_api.evaluate_tokens      # 24 meals + all questions, ~10 minutes
    uv run python -m happygut_api.evaluate_tokens --meals 60 --no-ask
    uv run --extra pii python -m happygut_api.evaluate_tokens --old-prompts   # the prompts before token caching

Caching (answer_cache.py): every row also records the input tokens the provider read from its prompt cache, and
`--repeat` (on by default) sends every meal and question a second time, to measure the answer cache.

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
OUT_BEFORE = REPO_ROOT / "evals" / "tokens_before_caching.json"  # --old-prompts: the same run with the earlier prompts
OLD_PROMPTS = {"meal-explanation": 2, "ask-plan": 1, "ask-answer": 1}  # data inside the instructions


def _route_tokens(route: dict | None) -> tuple[int, int, int, int, int]:
    """(input, output, model calls, input read from the provider's prompt cache, answers reused) over one trace."""
    if not route:
        return 0, 0, 0, 0, 0
    calls = sum(1 for a in route.get("attempts", []) if a.get("outcome") in ("ok", "weak", "error"))
    return (int(route.get("tokens_in", 0)), int(route.get("tokens_out", 0)), calls, int(route.get("tokens_cached", 0)),
            int(bool(route.get("cached"))))


def _sum(routes: list[dict | None]) -> dict:
    tin = tout = calls = cached = reused = 0
    for r in routes:
        a, b, c, d, e = _route_tokens(r)
        tin, tout, calls, cached, reused = tin + a, tout + b, calls + c, cached + d, reused + e
    return {"in": tin, "out": tout, "calls": calls, "cached": cached, "reused": reused}


def _add(*parts: dict) -> dict:
    return {k: sum(p.get(k, 0) for p in parts) for k in ("in", "out", "calls", "cached", "reused")}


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
            "tokens": {"perceive": p, "explain": e, "total": _add(p, e)},
        })
        r = rows[-1]["tokens"]["total"]
        print(f"  {kind} [{m['lang']}] {outcome} {r['in']}+{r['out']} tokens ({r['cached']} cached), {r['calls']} calls, "
              f"{ms} ms", flush=True)
        if r["calls"]:
            await asyncio.sleep(pause_s)  # Groq's free tier allows about 8,000 tokens a minute
    return rows


async def ask_rows(s, patients: dict, pause_s: float, repeat: bool = False) -> list[dict]:
    rows = []
    for q in json.loads((SETS / "ask_questions.json").read_text(encoding="utf-8"))["questions"]:
        started = time.perf_counter()
        reply = await s.assistant.ask(patients[q["persona"]], q["q"], q["lang"])
        ms = round((time.perf_counter() - started) * 1000)
        steps = {st["step"]: st for st in reply["trace"]["steps"]}
        plan = _sum([steps.get("plan", {}).get("route")])
        answer = _sum(steps.get("answer", {}).get("routes") or [])
        rows.append({
            "kind": ("safety" if q.get("safety") else "question") + ("_repeat" if repeat else ""), "lang": q["lang"], "text": q["q"], "ms": ms,
            "intent": reply["intent"], "plan": steps.get("plan", {}).get("method"), "source": reply["source"],
            "tokens": {"plan": plan, "answer": answer, "total": _add(plan, answer)},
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
    cached = sum(r["tokens"][key].get("cached", 0) for r in rows)
    return {"n": len(rows), "cached_calls": sum(1 for r in rows if r["tokens"][key].get("cached", 0)), "sum_in": sum(ins), "sum_out": sum(outs), "cached_in": cached,
            "cached_share": round(cached / sum(ins), 3) if sum(ins) else 0.0,
            "reused": sum(r["tokens"][key].get("reused", 0) for r in rows), "median_in": statistics.median(ins) if ins else 0, "median_out": statistics.median(outs) if outs else 0,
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
        again = [r for r in data["ask"] if r["kind"] == "question_repeat"]
        out["ask_repeat"] = stats(again) if again else None
    again = [r for r in data["meals"] if r["kind"] == "meal_repeat"]
    out["meals_repeat"] = stats(again) if again else None
    out["explain_cached_share"] = out["explain_only"]["cached_share"]
    return out


def caching_section(data: dict, sm: dict, before: dict | None) -> list[str]:
    """Provider prompt cache (fixed rules first) and our answer cache (the same request again)."""
    lines = ["", "## Token caching", "",
             "Three kinds of caching (decision AR23 in `docs/02-architecture.md`):", "",
             "1. **Provider prompt cache.** Groq (gpt-oss) and Gemini automatically reuse the start of a request they have "
             "seen recently and bill those input tokens at a lower price (Groq: half). It only works if the start is "
             "identical, so the prompts now put the fixed rules first and this request's data last "
             f"({', '.join(data.get('prompts', {}).values()) or 'current prompts'}). "
             "The providers report the cached tokens; we record them on every model attempt.",
             "2. **Explanation cache** (`explain_cache.py`). The same evidence packet in the same language: the "
             "explanation the guard accepted earlier is reused, after the guard checks it again. How often that happens "
             "in use is estimated on simulated patients in `CACHE.md`.",
             "3. **Answer cache** (`answer_cache.py`). The same words typed again (or the same photo), or the same Ask "
             "HappyGut question with the same facts for the same person: the earlier reading or answer, which passed "
             "its checks, is reused with no model call.", "",
             "In both, the verdict is still computed by the engine every time and red flags and medicine rules still run "
             "first. The repeat runs below were measured on 13 Dec before the two caches were combined, when the answer "
             "cache also held explanations under the same key (prompt version, language, diagnosis, evidence packet) "
             "with the same guard re-check; the explanation cache now does that step.", "",
             "| | Runs | Input tokens | Read from the provider's cache | Share | Answers reused | Model calls |",
             "|---|---|---|---|---|---|---|"]

    def row(name: str, st: dict | None) -> None:
        if st:
            lines.append(f"| {name} | {st['n']} | {_k(st.get('sum_in', 0))} | {_k(st.get('cached_in', 0))} | "
                         f"{100 * st.get('cached_share', 0):.0f}% | {st.get('reused', 0)} | {st['calls']} |")

    b = (before or {}).get("summary") or {}
    if b:
        row(f"Explanations, earlier prompts ({before.get('date')}, {', '.join(before.get('prompts', {}).values())})",
            b.get("explain_only"))
    row("Explanations, cache-friendly prompts", sm["explain_only"])
    row("Reading typed meals (Gemini)", sm["perceive_only"])
    if b.get("ask"):
        row("Ask HappyGut, earlier prompts", b.get("ask"))
    row("Ask HappyGut, cache-friendly prompts", sm.get("ask"))
    row("The same meals again", sm.get("meals_repeat"))
    row("The same questions again", sm.get("ask_repeat"))
    if b:
        def ask_templates(run: dict) -> int:
            return sum(1 for r in run.get("ask", []) if r["kind"] == "question" and r.get("source") == "template")
        lines += ["", f"Both runs used the same 30 meals and 24 questions. Free-tier limits differ from run to run: explanations "
                  f"that fell back to the fixed template were {b.get('template', 0)} of 30 with the earlier prompts and "
                  f"{sm['template']} of 30 now; Ask HappyGut answers that fell back were {ask_templates(before)} of 24 and "
                  f"{ask_templates(data)} of 24. A fallback sends less, so compare the cache share rather than the totals."]
    lines += ["", f"The provider reported cached input tokens on {sm['explain_only'].get('cached_calls', 0)} of "
              f"{sm['explain_only']['n']} meals' explanations. Our instructions are short, because the engine, not the "
              "model, holds the knowledge, so there is little for the provider's cache to reuse."]
    first, again = sm["meals"], sm.get("meals_repeat")
    if again:
        lines += ["", f"Sending the same {again['n']} meals again used {_k(again['sum_in'] + again['sum_out'])} tokens "
                  f"and {again['calls']} model calls, against {_k(first['sum_in'] + first['sum_out'])} tokens and "
                  f"{first['calls']} calls the first time."]
        firsts = [r for r in data["meals"] if r["kind"] == "meal"]
        repeats = [r for r in data["meals"] if r["kind"] == "meal_repeat"]
        called = [(f, r) for f, r in zip(firsts, repeats) if r["tokens"]["total"]["calls"]]
        fell_back = sum(1 for f, _ in called if f["explanation"] == "template")
        templates = sum(1 for f in firsts if f["explanation"] == "template")
        if called:
            lines.append(f"The {len(called)} meals that called a model again were ones whose first explanation had fallen back to the "
                         f"template ({fell_back} of {len(called)}): an answer that didn't pass is never stored, so it is tried again.")
        elif templates:
            lines.append(f"Every explanation that passed its checks was reused. The {templates} meals whose first explanation had "
                         "fallen back to the template are never stored, so they would be tried again; in this run they made no "
                         "new call because the models were still cooling down after free-tier quota errors.")
    return lines


def _k(n: float) -> str:
    return f"{n:,.0f}"


def markdown(data: dict, sm: dict, before: dict | None = None) -> str:
    # Cost per use comes from the run in which models answered the most explanations (free-tier limits make some
    # runs fall back to the template, which lowers the counts); the prompts of both runs hold the same text.
    head, hs = (before, before["summary"]) if before and before["summary"].get("template", 99) < sm["template"] else (data, sm)
    m, kb = hs["meals"], data.get("knowledge") or head.get("knowledge")
    lines = [
        "# Token use per feature", "",
        f"Run on {data['date']} by `uv run --extra pii python -m happygut_api.evaluate_tokens` on the simulated test accounts; "
        "every row in `tokens.json`. " + (
            f"**Cost per use** below is from the run of {head['date']} with {', '.join(head.get('prompts', {}).values())} "
            f"(every row in `{OUT_BEFORE.name}`), where {hs['template']} of {m['n']} explanations fell back to the template "
            f"against {sm['template']} in the caching run; the newer prompts hold the same text, reordered. "
            if head is before else "") + "Token counts are the providers' own (input + output), summed over every model "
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
    row("… English", hs["meals_en"])
    row("… Bangla", hs["meals_bn"])
    row("… reading the meal (only when a model read it)", hs["perceive_only"])
    row("… writing the explanation", hs["explain_only"])
    row("Meal check with a danger sign", hs["red_flags"])
    row("Ask HappyGut question", hs.get("ask"))
    row("Ask HappyGut, medicine or danger sign", hs.get("ask_safety"))
    lines += ["", "## Where the design saves tokens", "",
              "| Choice | What happened in this run |", "|---|---|",
              f"| The engine decides the verdict, so no model reasons over the knowledge base | "
              + (f"Our 109 dishes and 25 Rule Cards are {_k(kb['tokens'])} tokens ({kb['model']} tokenizer, counted, not run). "
                 f"A model asked to decide would need them in every check; our median check sends {_k(m['median_in'])} |"
                 if kb else "Not counted in this run |"),
              f"| Typed dish names are matched locally first | {hs['perception_skipped']} of {m['n']} typed meals needed no model to read them |",
              f"| Danger signs stop before any model | {hs['red_flags']['no_model'] if hs['red_flags'] else 0} of "
              f"{hs['red_flags']['n'] if hs['red_flags'] else 0} red-flag messages used 0 tokens |",
              f"| Small model first; a stronger one only when an answer fails a check | {hs['guard_retries']} of {m['n']} "
              f"explanations were rewritten after the guard; {hs['template']} fell back to the template |",
              "| Paper search runs locally; the app's question embeddings are computed offline | 0 embedding calls per meal check |"]
    if hs.get("ask"):
        lines.append(f"| Ask HappyGut: medicine and danger-sign questions are answered by rules | "
                     f"{hs['ask_safety']['no_model'] if hs.get('ask_safety') else 0} of "
                     f"{hs['ask_safety']['n'] if hs.get('ask_safety') else 0} used 0 tokens; "
                     f"{hs['ask_plan_by_rules']} of {hs['ask']['n']} questions were routed by rules when no model answered |")
    lines += caching_section(data, sm, before)
    lines += ["", "## Limits", "",
              "- Earlier runs of the cache-friendly prompts on 13 Dec: the first is kept in `tokens_caching_first_run.json` "
              "(10 of 30 explanations fell back to the template; the same 30 meals again used 16,518 tokens instead of "
              "71,505, because the 9 meals whose explanation had fallen back called a model again; Ask HappyGut input "
              "read from the provider's cache: 5%). A second started after the day's free quotas were spent "
              "(19 of 30 fell back) and is not used.",
              "- Typed meals written by the coding agent (the router benchmark set), not from users; no photos in this run.",
              "- Free-tier limits shape the numbers: when a model is out of quota, the router moves on, so a run on another "
              "day can pick different models.",
              "- The knowledge-base comparison counts tokens; it doesn't claim a model could decide verdicts well from them.", ""]
    return "\n".join(lines)


def use_old_prompts(s, settings) -> None:
    """The prompts before token caching, which put the per-request data inside the instructions."""
    from .prompts import load_prompt

    if getattr(s.flow.explainer, "prompt", None) is not None:
        s.flow.explainer.prompt = load_prompt(settings.prompts_dir, "meal-explanation", OLD_PROMPTS["meal-explanation"])
    models = getattr(s.assistant, "models", None)
    if models is not None:
        models.plan_prompt = load_prompt(settings.prompts_dir, "ask-plan", OLD_PROMPTS["ask-plan"])
        models.answer_prompt = load_prompt(settings.prompts_dir, "ask-answer", OLD_PROMPTS["ask-answer"])


async def run(n_meals: int, ask: bool, pause_s: float, repeat: bool = True, old_prompts: bool = False) -> dict:
    settings = get_settings()
    s = build_services(settings)
    if old_prompts:
        use_old_prompts(s, settings)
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
    if repeat and getattr(s.flow, "cache", None) is not None:
        print("the same meals and questions again (answer cache)", flush=True)
        rows += await meal_rows(s, nusrat, pick_meals(n_meals), "meal_repeat", pause_s)
        if ask_out is not None:
            ask_out += await ask_rows(s, patients, pause_s, repeat=True)
    return {"date": time.strftime("%Y-%m-%d"), "old_prompts": old_prompts,
            "prompts": {k: v.ref for k, v in (("meal-explanation", getattr(s.flow.explainer, "prompt", None)),
                                               ("ask-plan", getattr(getattr(s.assistant, "models", None), "plan_prompt", None)),
                                               ("ask-answer", getattr(getattr(s.assistant, "models", None), "answer_prompt", None)))
                        if v is not None},
            "answer_cache": s.flow.cache.stats() if getattr(s.flow, "cache", None) is not None else None,
            "models": {k: v["first"] for k, v in (s.router.describe() if s.router else {}).items()},
            "knowledge": knowledge_tokens(settings), "meals": rows, "ask": ask_out}


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--meals", type=int, default=24, help="typed meals, half English and half Bangla (max 60)")
    ap.add_argument("--no-ask", action="store_true", help="skip the Ask HappyGut questions")
    ap.add_argument("--report-only", action="store_true", help="recount the knowledge base and rewrite the report from tokens.json")
    ap.add_argument("--pause", type=float, default=6.0, help="seconds to wait after a model call (free-tier limits)")
    ap.add_argument("--no-repeat", action="store_true", help="skip the second pass that measures the answer cache")
    ap.add_argument("--old-prompts", action="store_true",
                    help=f"use the prompts before token caching ({OLD_PROMPTS}) and write {OUT_BEFORE.name} only")
    args = ap.parse_args(argv)
    if args.report_only:
        data = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        data["knowledge"] = data.get("knowledge") or knowledge_tokens(get_settings())
    else:
        data = asyncio.run(run(args.meals, not args.no_ask, args.pause, not args.no_repeat and not args.old_prompts,
                               args.old_prompts))
    sm = summary(data)
    data["summary"] = sm
    if args.old_prompts:
        OUT_BEFORE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(sm, ensure_ascii=False, indent=1))
        return
    before = json.loads(OUT_BEFORE.read_text(encoding="utf-8")) if OUT_BEFORE.exists() else None
    if before:
        before["summary"] = summary(before)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    OUT_MD.write_text(markdown(data, sm, before), encoding="utf-8")
    print(json.dumps(sm, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
