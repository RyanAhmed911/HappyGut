# Token use per feature

Run on 2026-12-13 by `uv run --extra pii python -m happygut_api.evaluate_tokens` on the simulated test accounts; every row in `tokens.json`. **Cost per use** below is from the run of 2026-12-13 with meal-explanation@v2, ask-plan@v1, ask-answer@v1 (every row in `tokens_before_caching.json`), where 2 of 30 explanations fell back to the template against 10 in the caching run; the newer prompts hold the same text, reordered. Token counts are the providers' own (input + output), summed over every model attempt, including weak answers and rewrites. A failed call that returned no usage counts as 0. Models: perceive_photo → gemini-flash-lite-latest, perceive_text_en → gemini-flash-lite-latest, perceive_text_bn → gemini-flash-lite-latest, explain → openai/gpt-oss-20b, ask_plan → gemini-flash-lite-latest, ask_answer → openai/gpt-oss-20b.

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

Two caches (`services/api/src/happygut_api/answer_cache.py`, decision AR23 in `docs/02-architecture.md`):

1. **Provider prompt cache.** Groq (gpt-oss) and Gemini automatically reuse the start of a request they have seen recently and bill those input tokens at a lower price (Groq: half). It only works if the start is identical, so the prompts now put the fixed rules first and this request's data last (meal-explanation@v3, ask-plan@v2, ask-answer@v2). The providers report the cached tokens; we record them on every model attempt.
2. **Answer cache.** The same words typed again (or the same photo), the same evidence packet or the same question with the same facts: the earlier answer, which passed its checks, is reused with no model call. The verdict is still computed by the engine every time, red flags and medicine rules still run first, and a stored explanation is checked by the guard again before it is shown.

| | Runs | Input tokens | Read from the provider's cache | Share | Answers reused | Model calls |
|---|---|---|---|---|---|---|
| Explanations, earlier prompts (2026-12-13, meal-explanation@v2, ask-plan@v1, ask-answer@v1) | 30 | 64,101 | 0 | 0% | 0 | 41 |
| Explanations, cache-friendly prompts | 30 | 41,699 | 1,024 | 2% | 0 | 33 |
| Reading typed meals (Gemini) | 15 | 10,405 | 0 | 0% | 0 | 17 |
| Ask HappyGut, earlier prompts | 24 | 40,820 | 0 | 0% | 0 | 51 |
| Ask HappyGut, cache-friendly prompts | 24 | 31,088 | 1,536 | 5% | 0 | 38 |
| The same meals again | 30 | 11,698 | 1,536 | 13% | 35 | 15 |
| The same questions again | 24 | 0 | 0 | 0% | 37 | 0 |

Both runs used the same 30 meals and 24 questions. Free-tier limits differ from run to run: explanations that fell back to the fixed template because no model answered were 2 of 30 with the earlier prompts and 10 of 30 now, so compare the cache share rather than the totals.

The provider reported cached input tokens on 2 of 30 meals' explanations. Our instructions are short, because the engine, not the model, holds the knowledge, so there is little for the provider's cache to reuse.

Sending the same 30 meals again used 16,518 tokens and 15 model calls, against 71,505 tokens and 54 calls the first time.
The 9 meals that called a model again were ones whose first explanation had fallen back to the template (9 of 9): an answer that didn't pass is never stored, so it is tried again.

## Limits

- A second run of the cache-friendly prompts on 13 Dec, with 20-second pauses, started after the day's free quotas were spent: 19 of 30 explanations fell back to the template, so it is not used.
- Typed meals written by the coding agent (the router benchmark set), not from users; no photos in this run.
- Free-tier limits shape the numbers: when a model is out of quota, the router moves on, so a run on another day can pick different models.
- The knowledge-base comparison counts tokens; it doesn't claim a model could decide verdicts well from them.
