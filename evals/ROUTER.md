# Which model for which job (model router benchmark)

Run on 2026-12-11 with the free keys the app uses, from our own machine (latency includes the network). Produced by `uv run python -m happygut_api.evaluate_router`; raw rows in `router.json`. The meals were written by the coding agent from our 109 approved dishes (`sets/router_meals.json`), not by users.

## 1. Reading a typed meal

Exact = the model named exactly the expected dishes (after matching to our dish list). Recall = share of expected dishes found. Errors = no answer (quota, overload, timeout, unusable output) after waiting out per-minute limits.

### English (30 meals)

| Model | Exact | Recall | Extra dishes per meal | Errors | Median time | 90th percentile |
|---|---|---|---|---|---|---|
| none (name matching) | 100% | 100% | 0.00 | 0 | 0.0 s | 0.0 s |
| gemini-flash-lite-latest | 100% | 100% | 0.00 | 0 | 0.7 s | 1.0 s |
| openai/gpt-oss-20b | 97% | 97% | 0.03 | 0 | 2.0 s | 6.1 s |
| openai/gpt-oss-120b | 97% | 97% | 0.03 | 0 | 4.8 s | 7.0 s |
| qwen/qwen3.8-27b | 80% | 80% | 0.04 | 4 (output 4) | 7.8 s | 16.8 s |
| gemma-4-31b-it | 77% | 87% | 0.00 | 1 (overloaded 1) | 14.5 s | 44.7 s |

**First choice for English:** gemini-flash-lite-latest

### Bangla script (30 meals)

| Model | Exact | Recall | Extra dishes per meal | Errors | Median time | 90th percentile |
|---|---|---|---|---|---|---|
| none (name matching) | 100% | 100% | 0.00 | 0 | 0.0 s | 0.0 s |
| gemini-flash-lite-latest | 97% | 97% | 0.03 | 0 | 0.7 s | 0.9 s |
| openai/gpt-oss-120b | 83% | 87% | 0.13 | 0 | 5.0 s | 7.0 s |
| openai/gpt-oss-20b | 80% | 88% | 0.13 | 0 | 5.0 s | 7.1 s |
| gemma-4-31b-it | 73% | 80% | 0.11 | 2 (overloaded 2) | 6.6 s | 16.2 s |
| qwen/qwen3.8-27b | 70% | 73% | 0.04 | 6 (output 6) | 7.8 s | 26.8 s |

**First choice for Bangla script:** gemini-flash-lite-latest

## 2. Writing the explanation

6 English and 6 Bangla meals for a simulated patient in a flare. Passed = the app's guard accepted the draft as written (every dish explained, sources cited from the packet, no banned words, right language). In the app a rejected draft goes to a different, stronger model, then to the template.

| Model | Passed | Why drafts failed | Errors | Median time |
|---|---|---|---|---|
| openai/gpt-oss-120b | 100% | — | 0 | 13.1 s |
| openai/gpt-oss-20b | 100% | — | 0 | 10.8 s |
| gemma-4-31b-it | 33% | missing 8, no_citation 7 | 0 | 4.5 s |
| gemini-flash-lite-latest | 8% | no_citation 11, verdict_label 1 | 0 | 1.0 s |

**First choice for explanations:** openai/gpt-oss-20b

## Limits

- 60 and 12 meals: enough to separate models that differ a lot, not small differences.
- "none (name matching)" is not a fair test here: on 11 Dec we added the dish names it missed in this set ("rice", "ভাত", "soft khichuri"), so it now knows every name in it. Before that it scored 87% exact in English and 77% in Bangla. Unseen spellings and mixed sentences are why the app still sends typed meals to a model.
- Free-tier speed and availability change by the hour (Gemma 4 was overloaded on 10 Dec); rerun before relying on a close result.
- Photos aren't measured here: the photo route keeps Flash-Lite first, Flash for hard photos, Gemma as the last resort.
