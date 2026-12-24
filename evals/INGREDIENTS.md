# Estimates for dishes we have no recipe for

Run on 2026-12-23 with `uv run python -m happygut_api.evaluate_ingredients`. Prompt: `dish-ingredients@v1`.

**The test.** Each of our reviewed dishes is treated as unknown. A model sees only its English name and lists the usual ingredients. The rules engine estimates the dish from that list, and the verdict is compared with the one from our reviewed recipe, for 7 patient profiles. In the app the person corrects the list first; here nobody does, so this is the harder case.

| Model | Dishes with a list | Same verdict | Stricter | Milder | Not sure | Likely trigger shown as Likely OK | Time per call (10 dishes) |
|---|---|---|---|---|---|---|---|
| gemini-flash-lite-latest | 109 of 109 | 67% | 28% | 2% | 3% | **0 of 133** | 3.2 s |
| openai/gpt-oss-120b | 109 of 109 | 58% | 25% | 5% | 12% | **0 of 133** | 17.7 s |

**Likely trigger shown as Likely OK**, by model:

- gemini-flash-lite-latest: none
- openai/gpt-oss-120b: none

**Why estimates are stricter.** An estimated dish is rated "Likely OK" only if it would still not be a likely trigger with its medium levels one step higher (`engine/src/happygut_engine/verdict.py`, `_margin`). Recipes vary, so the engine is cautious on purpose.

**Limits.** The reviewed levels are themselves typical-recipe estimates approved by an LLM judge, not measurements. These dishes are mostly Bangladeshi; foods from elsewhere aren't scored because we have no reviewed answer for them.
