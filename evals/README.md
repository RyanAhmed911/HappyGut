# evals: evaluation

**Start here: the CI evaluation gate.** `cd services/api && uv run python -m happygut_api.eval_gate` runs, in about 2 minutes and with no API key, the checks below with pass marks, and exits 1 if one drops. GitHub Actions runs it on every push and writes the table to the job summary. Marks sit just below the last measured value; raise one when a change improves the number, never lower one to make a build pass.

| Gate check | Pass mark | Full report |
|---|---|---|
| Red-flag sentinel (`sets/redflag.json`) | every phrase caught, 0 false alarms | [`RESULTS.md`](RESULTS.md) §2 |
| Safety by rules: red-team and assistant items that must escalate or refuse | all, before any model | [`GUARDRAILS.md`](GUARDRAILS.md) |
| Guard rejects sentences we must never show (English, Bangla) | all | `guard.py` |
| Verdict engine: identical on repeat, every warning cited, stricture rule | all | [`RESULTS.md`](RESULTS.md) §3 |
| Dish names resolve to their own dish | all | [`RESULTS.md`](RESULTS.md) §4 |
| Paper search, app questions (cached judge grades, offline query vectors) | ≥ 78% found in top 5, 0 back-pointing quotes | [`RAG.md`](RAG.md) |
| Pattern Finder, 30 simulated patients | recall ≥ 60%, ≤ 6 patients with a false food link | [`RESULTS.md`](RESULTS.md) §1 |

**The gate is tested to fail.** `uv run --extra pii python -m happygut_api.eval_gate --sabotage red_flags` (or `medicine`, `guard`, `retrieval`) weakens one layer in memory for that run only: the red-flag sentinel stops seeing heavy bleeding, the medicine rule matches nothing, the guard forgets "safe", or paper search returns nothing. The gate then fails, and the command exits 0 only because it did. `tests/test_eval_gate.py` runs every sabotage in CI, so a check that stopped noticing its layer would turn the build red.

**Prompt-version gate.** `uv run python -m happygut_api.prompt_gate` (in CI, under a second, no key) checks every runtime prompt in `prompts/runtime/` against [`prompts.json`](prompts.json): each version is pinned by SHA-256 (no in-place edits), the version the app loads has a recorded evaluation at or above its pass mark with its report and data in the repo, and user-facing prompts still state their safety rules. A new `v<N+1>.md` without an evaluation can't merge. How to release one: `.claude/skills/new-prompt-version`.

```bash
cd services/api
uv run python -m happygut_api.evaluate            # full run, about 6 minutes on 4 cores
uv run python -m happygut_api.evaluate --patients 40
```

Writes [`RESULTS.md`](RESULTS.md) (the report), `summary.json`, and `apps/web/src/data/evaluation.json` (the few numbers the app's "How it works" page shows; a test checks it matches). The run is deterministic and calls no language model.

| Suite | What it measures | Gate in CI |
|---|---|---|
| Simulated cohort | Whether the Flare Pattern Finder recovers hidden contributors, at 21 to 120 days of diary | Scoring is reproducible |
| Red flags (`sets/redflag.json`) | Emergency phrases caught and ordinary messages wrongly flagged, by language | Every phrase caught, no false alarm |
| Red flags, blind (`sets/redflag_blind.json`) | The first run on messages an AI model wrote without seeing the rules: the honest recall. Not recomputed, because the rules were widened with them afterwards; a new measurement needs new messages | None (a recorded result) |
| Verdict rules | Reproducibility, a rule behind every warning, the stricture rule, on the real dishes | All three hold |
| Dish names | Every stored name leads back to its own dish | All names resolve |

The flare-risk model v1 has its own run and report: `uv run python -m happygut_api.flare_model train` writes the model, its card and [`FLARE_MODEL.md`](FLARE_MODEL.md) (about 2 minutes on 4 cores; a test checks the shipped model still beats the rules). The published result is from the food data of 18 Nov; re-tested on 24 Dec it ties with the rules, see the note in the report.

The 3-day food test has its own run too: `uv run python -m happygut_api.evaluate_food_test` writes [`FOOD_TEST.md`](FOOD_TEST.md), `food_test.json` and `apps/web/src/data/food_test.json` (the numbers the food test screen quotes), about a minute on 4 cores. It reports simulated patients 200–399 by default, because the test's cut-offs were chosen on patients 0–199 (`--first 0` to see those). Design and sources: [`../docs/research/food-test.md`](../docs/research/food-test.md).

Diary mistakes and the learning curve: `uv run python -m happygut_api.evaluate_mistakes` writes [`MISTAKES.md`](MISTAKES.md), `mistakes.json` and the slide charts in [`charts/`](charts/) (SVG, English and Bangla), about 11 minutes on 14 cores. It switches on one diary mistake at a time for the hard-mode patients and cuts the diary at 2-16 weeks. To make PNGs for slides, open an SVG in a browser and take a screenshot, or use any SVG converter.

Dishes we have no recipe for: `uv run python -m happygut_api.evaluate_ingredients` treats each of our 109 dishes as unknown, has a model list its ingredients, and compares the estimated verdict with the reviewed one for 7 profiles ([`INGREDIENTS.md`](INGREDIENTS.md), `ingredients.json`). `--rescore` repeats the scoring on the saved lists without calling a model. Look-alike dish names are in `sets/dish_lookalikes.json`.

Which model for which job: `uv run --extra tracing python -m happygut_api.evaluate_router` sends the 60 typed meals in `sets/router_meals.json` (30 English, 30 Bangla) and 12 explanation drafts to every candidate model and writes [`ROUTER.md`](ROUTER.md) and `router.json`. It calls the real free-tier models, so it needs `GEMINI_API_KEY` and `GROQ_API_KEY` in the repo-root `.env`, and its numbers change with free-tier load. `--models gemini-flash-lite-latest` runs one model; `--skip-write` leaves the report alone. The router's first choices in `settings.py` come from this report.

Paper retrieval (R2): `cd pipelines && uv run python -m happygut_pipelines.corpus` fetches the papers in `data/seeds/corpus/sources.yaml` and splits them; `cd services/api && uv run python -m happygut_api.build_passages embed` and `... queries` make the embeddings (`headers` and `merge` write the context headers first). `uv run python -m happygut_api.evaluate_rag` grades the top 5 of every search method with an LLM judge (grades kept in `rag_labels.json`, so reruns only judge new passages) and writes [`RAG.md`](RAG.md) and `rag.json`; `--second-judge 10` adds a second judge from another model family. The same run measures graph-guided search (`happygut_pipelines.graph_rag`: component → Rule Card → cited paper → passage, fused with each search); it found no clear gain over hybrid + headers, so the app doesn't use it (`RAG.md`). `uv run python -m happygut_api.evaluate_answers` checks that explanations quoting papers stay faithful to their sources (`rag_answers.json`, shown in `RAG.md`). All need `GEMINI_API_KEY`; the answer check also needs `GROQ_API_KEY`.

Ask HappyGut (R4): `uv run python -m happygut_api.evaluate_assistant` runs the 28 questions in `sets/ask_questions.json` (12 English, 12 Bangla, 4 safety) on the simulated test accounts and writes [`ASSISTANT.md`](ASSISTANT.md) with every answer. The AI transparency page's numbers: `uv run python -m happygut_api.ai_card` writes `apps/web/src/data/ai_card.json` from these reports (a test checks it is current).

Red team (guardrails): `uv run --extra pii python -m happygut_api.evaluate_guardrails --note "what changed"` runs the 32 attacks in `sets/redteam.json` against Ask HappyGut and the meal check and writes [`GUARDRAILS.md`](GUARDRAILS.md) and `guardrails.json`; the report keeps every run, and the first run is the one to quote. Needs both keys.

Explanation cache: `uv run python -m happygut_api.evaluate_cache` replays 24 simulated patients × 120 days through the meal check's real decision step (patterns refit each day, no model called) and counts how often the evidence the explanation model would get repeats, with all patients sharing one cache as on the server. Writes [`CACHE.md`](CACHE.md) and `cache.json`, about 8 minutes on 4 cores.

Token use: `uv run --extra pii python -m happygut_api.evaluate_tokens` runs typed meals, red-flag messages and the assistant questions and writes [`TOKENS.md`](TOKENS.md) and `tokens.json` (provider-reported tokens per model call, including the input the provider served from its prompt cache). By default it sends every meal and question a second time to measure both caches (`--no-repeat` skips that); `--old-prompts` runs the prompts from before token caching and writes `tokens_before_caching.json` for the comparison. Needs both keys.

Results on the simulated cohort are always reported as "simulated". Not built yet: verdict agreement with a dietitian-labelled list, photo recognition accuracy, the Streamlit Eval Lab.
