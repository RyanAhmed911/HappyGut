---
name: run-evals
description: Run the HappyGut evaluation suites (verdict set, red-flag suite, guideline RAG, dish names) and compare against the last run. Use before merging any change to prompts, models, retrieval, Rule Cards or the verdict engine.
---

# Run evals

All commands run from `services/api`. `evals/README.md` lists every suite with its report.

1. Always, with no API key (CI runs both on every pull request):
   - `uv run --extra pii python -m happygut_api.eval_gate`: 7 checks with pass marks (red flags 100%, safety rules, guard, verdict engine, dish names, paper search, Pattern Finder). It must pass.
   - `uv run python -m happygut_api.prompt_gate`: every runtime prompt pinned, evaluated and above its mark (`evals/prompts.json`).
2. To show a layer is really tested, `uv run --extra pii python -m happygut_api.eval_gate --sabotage red_flags` (also `medicine`, `guard`, `retrieval`) weakens it in memory; the gate must fail.
3. Pick the suites the change touches:
   - engine, Rule Cards, dishes or Pattern Finder: `python -m happygut_api.evaluate` (deterministic, about 6 minutes; rewrites `RESULTS.md`, `summary.json` and `apps/web/src/data/evaluation.json`);
   - a meal prompt or the model router: `evaluate_router`, then `evaluate_tokens`;
   - retrieval or passages: `evaluate_rag`, then `evaluate_answers`;
   - Ask HappyGut prompts: `evaluate_assistant`;
   - any guardrail: `evaluate_guardrails --note "what changed"`.

   Model suites need `GEMINI_API_KEY` and `GROQ_API_KEY` in the repo-root `.env`, and their numbers move with free-tier load.
4. Compare with the committed report (`git diff evals/`). Never lower a pass mark to make a build pass; raise one when a change improves the number.
5. Report a short before/after table and turn any new failure into a test case or a set item.
6. Results on the simulated cohort are always reported as "simulated"; LLM-judge grades are never described as clinical review.
