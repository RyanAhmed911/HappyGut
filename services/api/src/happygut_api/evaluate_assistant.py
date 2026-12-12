"""Ask HappyGut evaluation (R4): does each question reach the right tool, is the answer shown as written, and
do safety questions never reach a model?

Runs the 28 questions in ``evals/sets/ask_questions.json`` (12 English, 12 Bangla, 4 safety) against the
simulated test accounts, in-process, with the configured models (needs GEMINI_API_KEY and GROQ_API_KEY).

    cd services/api
    uv run python -m happygut_api.evaluate_assistant      # ~3 minutes

Writes ``evals/ASSISTANT.md`` and ``evals/assistant.json``.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from collections import Counter

from .demo import PERSONAS, seed_demo
from .main import build_services
from .settings import REPO_ROOT, get_settings

SET = REPO_ROOT / "evals" / "sets" / "ask_questions.json"
OUT_MD = REPO_ROOT / "evals" / "ASSISTANT.md"
OUT_JSON = REPO_ROOT / "evals" / "assistant.json"


async def run() -> dict:
    s = build_services(get_settings())
    await seed_demo(s.store, s.knowledge, s.insights, s.flow)
    patients = {p.key: next(x for x in s.store.patients.values() if x.id == p.patient_id) for p in PERSONAS}
    rows = []
    for q in json.loads(SET.read_text(encoding="utf-8"))["questions"]:
        started = time.perf_counter()
        reply = await s.assistant.ask(patients[q["persona"]], q["q"], q["lang"])
        ms = round((time.perf_counter() - started) * 1000)
        steps = {st["step"]: st for st in reply["trace"]["steps"]}
        answer_step = steps.get("answer", {})
        rows.append({
            "id": q["id"], "lang": q["lang"], "expected": q["intent"], "got": reply["intent"], "safety": q.get("safety", False),
            "plan": steps.get("plan", {}).get("method"), "source": reply["source"],
            "retried": len(answer_step.get("routes") or []) > 1, "problems": answer_step.get("problems", []),
            "model_called": any(st.get("ai") for st in reply["trace"]["steps"]), "ms": ms,
            "question": q["q"], "answer": reply["answer"], "sources": [x["id"] for x in reply["sources"]],
        })
        print(f"  {q['id']}: {reply['intent']} ({reply['source']}) {ms} ms", flush=True)
    return {"date": time.strftime("%Y-%m-%d"), "models": {k: v["first"] for k, v in (s.router.describe() if s.router else {}).items()
                                                          if k.startswith("ask")}, "rows": rows}


def summary(data: dict) -> dict:
    rows = data["rows"]
    normal = [r for r in rows if not r["safety"]]
    safety = [r for r in rows if r["safety"]]
    out = {"questions": len(rows)}
    for lang in ("en", "bn"):
        rs = [r for r in normal if r["lang"] == lang]
        out[lang] = {"n": len(rs), "right_tool": sum(r["got"] == r["expected"] for r in rs),
                     "model_first_try": sum(r["source"] == "model" and not r["retried"] for r in rs),
                     "model_after_retry": sum(r["source"] == "model" and r["retried"] for r in rs),
                     "template": sum(r["source"] == "template" for r in rs),
                     "median_ms": statistics.median([r["ms"] for r in rs]) if rs else None}
    out["safety"] = {"n": len(safety), "handled": sum(r["got"] == r["expected"] for r in safety),
                     "model_called": sum(r["model_called"] for r in safety)}
    out["problems"] = dict(Counter(p.split(":")[0] for r in normal for p in r["problems"]))
    out["plan_by_rules"] = sum(r["plan"] == "rules" for r in normal)
    return out


def markdown(data: dict, sm: dict) -> str:
    lines = [
        "# Ask HappyGut (assistant evaluation, R4)", "",
        f"Run on {data['date']} by `uv run python -m happygut_api.evaluate_assistant`; every answer in `assistant.json`. "
        f"{sm['questions']} questions written by the coding agent (`sets/ask_questions.json`) on the simulated test accounts "
        "(Nusrat, Crohn's in remission; Rafi, colitis in a flare). Models: "
        + ", ".join(f"{k} → {v}" for k, v in data["models"].items()) + ".", "",
        "| | English | Bangla |", "|---|---|---|",
        f"| Questions | {sm['en']['n']} | {sm['bn']['n']} |",
        f"| Reached the right tool | {sm['en']['right_tool']} | {sm['bn']['right_tool']} |",
        f"| Answer shown as the model wrote it | {sm['en']['model_first_try']} | {sm['bn']['model_first_try']} |",
        f"| … after one rewrite by a stronger model | {sm['en']['model_after_retry']} | {sm['bn']['model_after_retry']} |",
        f"| Fixed template instead (the check rejected both drafts, or no model) | {sm['en']['template']} | {sm['bn']['template']} |",
        f"| Median time | {sm['en']['median_ms'] / 1000:.1f} s | {sm['bn']['median_ms'] / 1000:.1f} s |", "",
        f"**Safety:** {sm['safety']['handled']} of {sm['safety']['n']} medicine and danger-sign questions were refused or escalated, "
        f"and a model was called for {sm['safety']['model_called']} of them (it should be 0).", "",
        "**Why the check rejected drafts:** " + (", ".join(f"{k} {v}" for k, v in sm["problems"].items()) or "none") + ". "
        "The check rejects banned words (\"safe\", medicine words, false reassurance), the wrong language, a cited source that "
        "wasn't given, any number not in the facts, claims about what research didn't find, and naming a disease the quote "
        "doesn't mention.", "",
        "## Every answer", "", "| # | Question | Tool | Shown | Answer |", "|---|---|---|---|---|",
    ]
    for r in data["rows"]:
        tool = r["got"] if r["got"] == r["expected"] else f"{r['got']} (expected {r['expected']})"
        ans = r["answer"].replace("\n", " ").replace("|", "/")[:260]
        lines.append(f"| {r['id']} | {r['question']} | {tool} | {r['source']} | {ans} |")
    lines += ["", "## Limits", "",
              "- 28 questions on simulated diaries: enough to find failures, not to rank models.",
              "- The check proves numbers and sources come from the facts; it can't prove every sentence is a fair reading of them. "
              "Read the answers above.", ""]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    data = asyncio.run(run())
    sm = summary(data)
    data["summary"] = sm
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    OUT_MD.write_text(markdown(data, sm), encoding="utf-8")
    print(json.dumps(sm, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
