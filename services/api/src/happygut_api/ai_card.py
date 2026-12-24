"""The numbers on the AI transparency page (/about/ai), taken from the evaluation files so they can't drift.

Reads ``evals/router.json`` (model router benchmark), ``evals/ingredients.json`` (dishes we have no recipe for), ``evals/rag.json`` and ``evals/rag_answers.json`` (paper
search and faithfulness), ``evals/summary.json`` (red flags by language) and the flare model's card, and writes
``apps/web/src/data/ai_card.json``. A test checks the web copy is current.

    cd services/api
    uv run python -m happygut_api.ai_card
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .evaluate_router import BASELINE, read_summary, write_summary
from .settings import REPO_ROOT, Settings

EVALS = REPO_ROOT / "evals"
WEB = REPO_ROOT / "apps" / "web" / "src" / "data" / "ai_card.json"
FLARE_CARD = Path(__file__).parent / "models" / "flare-risk-v1.json"


def _r(x: float | None, d: int = 3) -> float | None:
    return None if x is None else round(x, d)


def build() -> dict:
    s = Settings(_env_file=None)  # the configured defaults, not this machine's .env
    router = json.loads((EVALS / "router.json").read_text(encoding="utf-8"))
    rag = json.loads((EVALS / "rag.json").read_text(encoding="utf-8"))
    answers = json.loads((EVALS / "rag_answers.json").read_text(encoding="utf-8"))
    summary = json.loads((EVALS / "summary.json").read_text(encoding="utf-8"))
    flare = json.loads(FLARE_CARD.read_text(encoding="utf-8"))
    ask = json.loads((EVALS / "assistant.json").read_text(encoding="utf-8"))["summary"]

    listed = {r["model"]: r["score"] for r in json.loads((EVALS / "ingredients.json").read_text(encoding="utf-8"))["results"]}
    ing = listed[s.ingredients_model]

    def read_by_lang(model: str) -> dict:
        rows = router["read"].get(model, [])
        out = {}
        for lang in ("en", "bn"):
            sm = read_summary([r for r in rows if r["lang"] == lang])
            out[lang] = {"exact": _r(sm["exact"]), "meals": sm["n"], "median_ms": sm["median_ms"]}
        return out

    def write_by_lang(model: str) -> dict:
        rows = router["write"].get(model, [])
        out = {}
        for lang in ("en", "bn"):
            sm = write_summary([r for r in rows if r["lang"] == lang])
            out[lang] = {"passed": _r(sm["passed"]), "meals": sm["n"]}
        return out

    read_models = [m for m in router["read"] if m != BASELINE]
    reading = {m: read_by_lang(m) for m in read_models}
    writing = {m: write_by_lang(m) for m in router["write"]}
    gap = {m: _r(v["en"]["exact"] - v["bn"]["exact"]) for m, v in reading.items()
           if v["en"]["exact"] is not None and v["bn"]["exact"] is not None}

    runs = rag["runs"]
    hybrid = runs.get("hybrid + headers") or runs["hybrid"]
    flags = summary["red_flags"]["by_language"]
    with_papers = answers["summary"]["with papers"]
    without = answers["summary"]["without papers"]
    test = flare["test"]
    guard_runs = json.loads((EVALS / "guardrails.json").read_text(encoding="utf-8")).get("runs", []) \
        if (EVALS / "guardrails.json").exists() else []
    token_run = json.loads((EVALS / "tokens.json").read_text(encoding="utf-8")) if (EVALS / "tokens.json").exists() else {}
    tokens = token_run.get("summary")
    # Cost per use from the run where models answered the most explanations, as evals/TOKENS.md does (free-tier limits
    # make some runs fall back to the template); the caching numbers always come from tokens.json.
    base_file = EVALS / "tokens_before_caching.json"
    base = json.loads(base_file.read_text(encoding="utf-8")).get("summary") if base_file.exists() else None
    cost = base if base and tokens and base.get("template", 99) < tokens.get("template", 0) else tokens

    return {
        "dates": {"router": router["date"], "rag": answers["date"], "red_flags": summary["date"], "flare_model": flare["trained"][:10]},
        "routes": {
            "read_text_en": s.text_model_en, "read_text_bn": s.text_model_bn, "read_photo": s.perception_model,
            "read_photo_hard": s.perception_fallback_model, "explain": s.explanation_model,
            "explain_stronger": s.explanation_fallback_model, "backup": s.backup_model, "ingredients": s.ingredients_model,
            "ingredients_backup": s.strong_text_model, "screen": s.injection_model,
            "embeddings": rag.get("embedding_model") or "gemini-embedding-001",
        },
        "reading": reading,
        "reading_gap_en_minus_bn": gap,
        "writing": writing,
        "ingredients": {"dishes": ing["dishes"], "same": _r(ing["same"] / ing["assessments"]),
                        "stricter": _r(ing["stricter"] / ing["assessments"]), "milder": _r(ing["milder"] / ing["assessments"]),
                        "triggers": ing["triggers"], "shown_ok": len(ing["trigger_shown_as_ok"])},
        "papers": {
            "papers": rag["papers"], "passages": rag["passages"], "method": "hybrid + headers" if "hybrid + headers" in runs else "hybrid",
            "found_app": hybrid["sets"]["app"]["success"], "found_en": hybrid["sets"]["free_en"]["success"],
            "found_bn": hybrid["sets"]["free_bn"]["success"], "keyword_bn": runs["keyword"]["sets"]["free_bn"]["success"],
            "faithful_with_papers": with_papers["faithfulness"], "faithful_without": without["faithfulness"],
            "judge_kappa": rag.get("agreement", {}).get("kappa"),
        },
        "red_flags": {lang: {"caught": v["caught"], "phrases": v["phrases"], "false_alarms": v["false_alarms"],
                             "ordinary": v["ordinary_messages"]} for lang, v in flags.items()},
        "assistant": {"questions": ask["en"]["n"] + ask["bn"]["n"],
                      "right_tool": ask["en"]["right_tool"] + ask["bn"]["right_tool"],
                      "model_shown": sum(ask[lang]["model_first_try"] + ask[lang]["model_after_retry"] for lang in ("en", "bn")),
                      "safety": ask["safety"]["n"], "safety_handled": ask["safety"]["handled"],
                      "safety_model_called": ask["safety"]["model_called"]},
        "red_team": {"first": guard_runs[0]["passed"], "latest": guard_runs[-1]["passed"], "attacks": guard_runs[-1]["n"],
                     "date": guard_runs[-1]["date"]} if guard_runs else None,
        "tokens": {"meal_median": round(cost["meals"]["median_in"] + cost["meals"]["median_out"]),
                   "meal_no_model": cost["perception_skipped"], "meals": cost["meals"]["n"],
                   "ask_median": round(cost["ask"]["median_in"] + cost["ask"]["median_out"]) if cost.get("ask") else None,
                   "knowledge_base": (token_run.get("knowledge") or {}).get("tokens"),
                   # The answer cache: the same meals sent again (answer_cache.py)
                   "repeat_first": tokens["meals"].get("sum_in", 0) + tokens["meals"].get("sum_out", 0)
                   if tokens.get("meals_repeat") else None,
                   "repeat_again": tokens["meals_repeat"]["sum_in"] + tokens["meals_repeat"]["sum_out"]
                   if tokens.get("meals_repeat") else None} if tokens else None,
        "flare_model": {"auc": test["v1"]["roc_auc"], "auc_rules": test["v0"]["roc_auc"],
                        "top10_caught": test["v1"]["top_10_percent"]["recall"], "top10_rules": test["v0"]["top_10_percent"]["recall"],
                        "trained_on": flare["trained_on"]},
    }


def write(path: Path = WEB) -> Path:
    path.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"wrote {write().relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
