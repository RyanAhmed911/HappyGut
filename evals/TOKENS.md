# Token use per feature

Run on 2026-12-13 by `uv run --extra pii python -m happygut_api.evaluate_tokens` on the simulated test accounts; every row in `tokens.json`. Token counts are the providers' own (input + output), summed over every model attempt, including weak answers and rewrites. A failed call that returned no usage counts as 0. Models: perceive_photo → gemini-flash-lite-latest, perceive_text_en → gemini-flash-lite-latest, perceive_text_bn → gemini-flash-lite-latest, explain → openai/gpt-oss-20b, ask_plan → gemini-flash-lite-latest, ask_answer → openai/gpt-oss-20b.

## What one use costs

| Feature | Runs | Median tokens in | Median tokens out | Mean total | Most | No model call | Median time |
|---|---|---|---|---|---|---|---|
| Meal check, typed (all) | 30 | 2,404 | 820 | 3,384 | 6,598 | 0 of 30 | 3.8 s |
| … English | 15 | 2,432 | 846 | 3,309 | 4,733 | 0 of 15 | 8.7 s |
| … Bangla | 15 | 2,375 | 814 | 3,460 | 6,598 | 0 of 15 | 2.7 s |
| … reading the meal (only when a model read it) | 17 | 716 | 87 | 798 | 831 | 0 of 17 | 4.7 s |
| … writing the explanation | 30 | 1,883 | 760 | 2,932 | 6,598 | 0 of 30 | 3.8 s |
| Meal check with a danger sign | 4 | 0 | 0 | 0 | 0 | 4 of 4 | 0.0 s |
| Ask HappyGut question | 24 | 1,745 | 380 | 2,248 | 4,536 | 0 of 24 | 4.5 s |
| Ask HappyGut, medicine or danger sign | 4 | 0 | 0 | 0 | 0 | 4 of 4 | 0.0 s |

## Where the design saves tokens

| Choice | What happened in this run |
|---|---|
| The engine decides the verdict, so no model reasons over the knowledge base | Our 109 dishes and 25 Rule Cards are 55,505 tokens (gemini-flash-lite-latest tokenizer, counted, not run). A model asked to decide would need them in every check; our median check sends 2,404 |
| Typed dish names are matched locally first | 13 of 30 typed meals needed no model to read them |
| Danger signs stop before any model | 4 of 4 red-flag messages used 0 tokens |
| Small model first; a stronger one only when an answer fails a check | 1 of 30 explanations were rewritten after the guard; 0 fell back to the template |
| Paper search runs locally; the app's question embeddings are computed offline | 0 embedding calls per meal check |
| Ask HappyGut: medicine and danger-sign questions are answered by rules | 4 of 4 used 0 tokens; 0 of 24 questions were routed by rules when no model answered |

## Limits

- Typed meals written by the coding agent (the router benchmark set), not from users; no photos in this run.
- Free-tier limits shape the numbers: when a model is out of quota, the router moves on, so a run on another day can pick different models.
- The knowledge-base comparison counts tokens; it doesn't claim a model could decide verdicts well from them.
