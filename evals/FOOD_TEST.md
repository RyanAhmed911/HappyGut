# HappyGut evaluation: the 3-day food test

## 1d. The 3-day food test, on simulated patients

*200 simulated patients with realistic diaries (hard mode; patients 200-399, not the ones the test's cut-offs were chosen on), Pattern Finder patterns-v0.2, run 2026-12-09. Simulated data only.*

For every food the Pattern Finder calls likely or possible after 120 days, the app's test plan is built from the patient's own logged dishes (3 days with more of it, then 3 without, other suspected foods kept low), the six days are simulated with the patient's hidden truth, and the test is scored (`happygut_engine.food_test`).

| Food flagged by the diary | Tests | Linked | Unclear: repeat | Not linked | No plan possible |
|---|---|---|---|---|---|
| Really a trigger | 112 | 71 (63%) | 37 (33%) | 4 (4%) | 0 |
| Not a trigger (a false link from the diary) | 237 | 13 (5%) | 59 (25%) | 165 (70%) | 0 |
| Flagged likely, really a trigger | 67 | 49 (73%) | 17 (25%) | 1 (1%) | 0 |
| Flagged likely, not a trigger | 21 | 4 (19%) | 6 (29%) | 11 (52%) | 0 |

Reproduce: `cd services/api; uv run python -m happygut_api.evaluate_food_test`.
