# evals: evaluation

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
| Verdict rules | Reproducibility, a rule behind every warning, the stricture rule, on the real dishes | All three hold |
| Dish names | Every stored name leads back to its own dish | All names resolve |

The flare-risk model v1 has its own run and report: `uv run python -m happygut_api.flare_model train` writes the model, its card and [`FLARE_MODEL.md`](FLARE_MODEL.md) (about 2 minutes on 4 cores; a test checks the shipped model still beats the rules).

The 3-day food test has its own run too: `uv run python -m happygut_api.evaluate_food_test` writes [`FOOD_TEST.md`](FOOD_TEST.md), `food_test.json` and `apps/web/src/data/food_test.json` (the numbers the food test screen quotes), about a minute on 4 cores. It reports simulated patients 200–399 by default, because the test's cut-offs were chosen on patients 0–199 (`--first 0` to see those). Design and sources: [`../docs/research/food-test.md`](../docs/research/food-test.md).

Diary mistakes and the learning curve: `uv run python -m happygut_api.evaluate_mistakes` writes [`MISTAKES.md`](MISTAKES.md), `mistakes.json` and the slide charts in [`charts/`](charts/) (SVG, English and Bangla), about 11 minutes on 14 cores. It switches on one diary mistake at a time for the hard-mode patients and cuts the diary at 2-16 weeks. To make PNGs for slides, open an SVG in a browser and take a screenshot, or use any SVG converter.

Which model for which job: `uv run --extra tracing python -m happygut_api.evaluate_router` sends the 60 typed meals in `sets/router_meals.json` (30 English, 30 Bangla) and 12 explanation drafts to every candidate model and writes [`ROUTER.md`](ROUTER.md) and `router.json`. It calls the real free-tier models, so it needs `GEMINI_API_KEY` and `GROQ_API_KEY` in the repo-root `.env`, and its numbers change with free-tier load. `--models gemini-flash-lite-latest` runs one model; `--skip-write` leaves the report alone. The router's first choices in `settings.py` come from this report.

Paper retrieval (R2): `cd pipelines && uv run python -m happygut_pipelines.corpus` fetches the papers in `data/seeds/corpus/sources.yaml` and splits them; `cd services/api && uv run python -m happygut_api.build_passages embed` and `... queries` make the embeddings (`headers` and `merge` write the context headers first). `uv run python -m happygut_api.evaluate_rag` grades the top 5 of every search method with an LLM judge (grades kept in `rag_labels.json`, so reruns only judge new passages) and writes [`RAG.md`](RAG.md) and `rag.json`; `--second-judge 10` adds a second judge from another model family. `uv run python -m happygut_api.evaluate_answers` checks that explanations quoting papers stay faithful to their sources (`rag_answers.json`, shown in `RAG.md`). All need `GEMINI_API_KEY`; the answer check also needs `GROQ_API_KEY`.

Ask HappyGut (R4): `uv run python -m happygut_api.evaluate_assistant` runs the 28 questions in `sets/ask_questions.json` (12 English, 12 Bangla, 4 safety) on the simulated test accounts and writes [`ASSISTANT.md`](ASSISTANT.md) with every answer. The AI transparency page's numbers: `uv run python -m happygut_api.ai_card` writes `apps/web/src/data/ai_card.json` from these reports (a test checks it is current).

Results on the simulated cohort are always reported as "simulated". Not built yet: verdict agreement with a dietitian-labelled list, photo recognition accuracy, the Streamlit Eval Lab.
