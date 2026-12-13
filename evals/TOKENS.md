# Token use per feature

Run on 2026-12-13 by `uv run --extra pii python -m happygut_api.evaluate_tokens` on the simulated test accounts; every row in `tokens.json`. **Cost per use** below is from the run of 2026-12-13 with meal-explanation@v2, ask-plan@v1, ask-answer@v1 (every row in `tokens_before_caching.json`), where 2 of 30 explanations fell back to the template against 3 in the caching run; the newer prompts hold the same text, reordered. Token counts are the providers' own (input + output), summed over every model attempt, including weak answers and rewrites. A failed call that returned no usage counts as 0. Models: perceive_photo → gemini-flash-lite-latest, perceive_text_en → gemini-flash-lite-latest, perceive_text_bn → gemini-flash-lite-latest, explain → openai/gpt-oss-20b, ask_plan → gemini-flash-lite-latest, ask_answer → openai/gpt-oss-20b.

## What one use costs

| Feature | Runs | Median tokens in | Median tokens out | Mean total | Most | No model call | Median time |
|---|---|---|---|---|---|---|---|
| Meal check, typed (all) | 30 | 2,267 | 980 | 3,530 | 8,004 | 0 of 30 | 4.5 s |
| … English | 15 | 2,371 | 1,001 | 3,955 | 8,004 | 0 of 15 | 4.9 s |
| … Bangla | 15 | 2,210 | 874 | 3,104 | 4,938 | 0 of 15 | 4.3 s |
| … reading the meal (only when a model read it) | 17 | 690 | 130 | 807 | 944 | 0 of 17 | 4.8 s |
| … writing the explanation | 30 | 1,883 | 898 | 3,072 | 7,278 | 0 of 30 | 4.5 s |
| Meal check with a danger sign | 4 | 0 | 0 | 0 | 0 | 4 of 4 | 0.0 s |
| Ask HappyGut question | 24 | 1,745 | 401 | 2,173 | 3,794 | 0 of 24 | 2.2 s |
| Ask HappyGut, medicine or danger sign | 4 | 0 | 0 | 0 | 0 | 4 of 4 | 0.0 s |

## Where the design saves tokens

| Choice | What happened in this run |
|---|---|
| The engine decides the verdict, so no model reasons over the knowledge base | Our 109 dishes and 25 Rule Cards are 55,505 tokens (gemini-flash-lite-latest tokenizer, counted, not run). A model asked to decide would need them in every check; our median check sends 2,267 |
| Typed dish names are matched locally first | 13 of 30 typed meals needed no model to read them |
| Danger signs stop before any model | 4 of 4 red-flag messages used 0 tokens |
| Small model first; a stronger one only when an answer fails a check | 4 of 30 explanations were rewritten after the guard; 2 fell back to the template |
| Paper search runs locally; the app's question embeddings are computed offline | 0 embedding calls per meal check |
| Ask HappyGut: medicine and danger-sign questions are answered by rules | 4 of 4 used 0 tokens; 0 of 24 questions were routed by rules when no model answered |

## Token caching

Three kinds of caching (decision AR23 in `docs/02-architecture.md`):

1. **Provider prompt cache.** Groq (gpt-oss) and Gemini automatically reuse the start of a request they have seen recently and bill those input tokens at a lower price (Groq: half). It only works if the start is identical, so the prompts now put the fixed rules first and this request's data last (meal-explanation@v3, ask-plan@v2, ask-answer@v2). The providers report the cached tokens; we record them on every model attempt.
2. **Explanation cache** (`explain_cache.py`). The same evidence packet in the same language: the explanation the guard accepted earlier is reused, after the guard checks it again. How often that happens in use is estimated on simulated patients in `CACHE.md`.
3. **Answer cache** (`answer_cache.py`). The same words typed again (or the same photo), or the same Ask HappyGut question with the same facts for the same person: the earlier reading or answer, which passed its checks, is reused with no model call.

In both, the verdict is still computed by the engine every time and red flags and medicine rules still run first. The repeat runs below were measured on 13 Dec before the two caches were combined, when the answer cache also held explanations under the same key (prompt version, language, diagnosis, evidence packet) with the same guard re-check; the explanation cache now does that step.

| | Runs | Input tokens | Read from the provider's cache | Share | Answers reused | Model calls |
|---|---|---|---|---|---|---|
| Explanations, earlier prompts (2026-12-13, meal-explanation@v2, ask-plan@v1, ask-answer@v1) | 30 | 64,101 | 0 | 0% | 0 | 41 |
| Explanations, cache-friendly prompts | 30 | 57,558 | 2,048 | 4% | 0 | 34 |
| Reading typed meals (Gemini) | 17 | 11,836 | 0 | 0% | 0 | 19 |
| Ask HappyGut, earlier prompts | 24 | 40,820 | 0 | 0% | 0 | 51 |
| Ask HappyGut, cache-friendly prompts | 24 | 17,524 | 0 | 0% | 0 | 22 |
| The same meals again | 30 | 0 | 0 | 0% | 44 | 0 |
| The same questions again | 24 | 0 | 0 | 0% | 21 | 0 |

Both runs used the same 30 meals and 24 questions. Free-tier limits differ from run to run: explanations that fell back to the fixed template were 2 of 30 with the earlier prompts and 3 of 30 now; Ask HappyGut answers that fell back were 2 of 24 and 15 of 24. A fallback sends less, so compare the cache share rather than the totals.

The provider reported cached input tokens on 4 of 30 meals' explanations. Our instructions are short, because the engine, not the model, holds the knowledge, so there is little for the provider's cache to reuse.

Sending the same 30 meals again used 0 tokens and 0 model calls, against 95,496 tokens and 53 calls the first time.
Every explanation that passed its checks was reused. The 3 meals whose first explanation had fallen back to the template are never stored, so they would be tried again; in this run they made no new call because the models were still cooling down after free-tier quota errors.

## Limits

- Earlier runs of the cache-friendly prompts on 13 Dec: the first is kept in `tokens_caching_first_run.json` (10 of 30 explanations fell back to the template; the same 30 meals again used 16,518 tokens instead of 71,505, because the 9 meals whose explanation had fallen back called a model again; Ask HappyGut input read from the provider's cache: 5%). A second started after the day's free quotas were spent (19 of 30 fell back) and is not used.
- Typed meals written by the coding agent (the router benchmark set), not from users; no photos in this run.
- Free-tier limits shape the numbers: when a model is out of quota, the router moves on, so a run on another day can pick different models.
- The knowledge-base comparison counts tokens; it doesn't claim a model could decide verdicts well from them.
