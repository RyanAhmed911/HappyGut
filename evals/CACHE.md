# Explanation cache: how often is an explanation reused?

Run on 2026-12-13 by `uv run python -m happygut_api.evaluate_cache`; raw numbers in `cache.json`. **All 24 patients are simulated** (the cohort of `RESULTS.md`, 120 days each; even-numbered patients have Crohn's disease, odd ones ulcerative colitis; two in three use Bangla). No model was called.

Each logged meal went through the meal check's real decision step with the person's patterns refit on their diary so far, giving 8,340 meal checks (every simulated dish is in the knowledge base, so each would ask the model for an explanation). The cache key is the exact evidence the model would get (`explain_cache.py`, prompt meal-explanation@v2): the dishes, rules, paper quote, and this person's pattern counts. All patients share one cache, as on the server: 1,000 entries, kept 7 days.

| How people use it | Explanations asked for | Reused from the cache (shared) | Reused if each person had their own cache | Reuse when personal patterns are in the evidence | Reuse when they aren't | Model tokens saved |
|---|---|---|---|---|---|---|
| every meal | 8,340 | 21% (1,781) | 9% | 18% | 44% | ≈ 4,707,183 (at 2,643 a call) |
| one a day | 2,780 | 12% (347) | 3% | 11% | 26% | ≈ 917,121 (at 2,643 a call) |

## What this means

- Reuse happens when the evidence is exactly the same: the same dishes, disease state and language, and no change in the person's pattern counts since the last time. A new diary entry that changes a count makes a new key, so an explanation is never reused once the evidence behind it has moved.
- A shared cache helps most before a person has patterns (the first 14 days, or no linked food): their evidence is then the same as anyone else's with the same diagnosis and state.
- Only explanations the output guard accepted are kept, and a cached one is checked by the guard again before it is shown. The cache is in memory only, holds no name or typed text, and is emptied when the server restarts.

## Limits

- Simulated people eat from the app's dish list with simulated habits; real menus repeat differently.
- Real users check some meals, not all; the two rows bracket that. A small free-tier server restarts when idle, which empties the cache, so real reuse can be lower.
- Tokens saved assume every miss costs the median explanation call and that the first answer passes the guard.
